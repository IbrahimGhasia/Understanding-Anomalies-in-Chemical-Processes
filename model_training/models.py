"""The two forecasters for Task 2: Ridge regression and an LSTM.

Both follow the same contract as the starter code:
    fit(X, y)       X: (windows, 180, 11) scaled history, y: (windows, 30, 11) scaled target
    predict(X)      returns (windows, 30, 11) scaled forecasts

Both models predict the CHANGE from the last observed reading instead of the raw
value ("residual to persistence"). With no information a model therefore falls back
to "the sensor stays where it is", which is a much better default for slow process
signals than "the sensor returns to its training mean".
"""
from dataclasses import dataclass

import numpy as np
import torch
from sklearn.linear_model import Ridge
from torch import nn

SEED = 42


def validation_split(n_windows, fraction=0.2):
    """Index arrays for a time-ordered split: the last `fraction` of windows validate.

    Neighbouring windows overlap by 150 s, so a random split would leak almost
    identical windows into validation. A contiguous block avoids that.
    """
    cut = int(round(n_windows * (1 - fraction)))
    return np.arange(cut), np.arange(cut, n_windows)


def _last_value(X):
    """Last observed reading of every window, repeated over the 30 s horizon."""
    return X[:, -1:, :]


class Persistence:
    """Reference only: forecast that every sensor keeps its last value."""

    name = "Persistence"

    def fit(self, X, y):
        return self

    def predict(self, X):
        return np.repeat(_last_value(X), 30, axis=1)


# =============================================================================
# Model A: Ridge regression
# =============================================================================
class RidgeForecaster:
    """Linear model predicting all 30 x 11 changes from a compressed history.

    Features per window (209 in total for block=10):
      - the last reading of each sensor                      (11)
      - the mean of every 10 s block of the 180 s history,
        relative to the last reading                         (18 blocks x 11)
    Feeding all 1,980 raw readings made the model fit second-to-second noise
    (292 training windows only); alpha then went to the top of the grid and the
    model collapsed to persistence. Block means keep the trend, drop the noise.

    relative_inputs=True leaves out the last readings (absolute levels), like the LSTM.
    The anomalous day often runs at other levels than the normal day (OP22: T709 is 40
    standard deviations higher); with levels as input Ridge then extrapolates and its
    forecast is wrong for the whole run.
    """

    name = "Ridge"

    def __init__(self, alphas=(0.1, 1, 10, 100, 1_000, 10_000, 100_000), block=10, relative_inputs=False):
        self.alphas = alphas
        self.block = block
        self.relative_inputs = relative_inputs
        self.alpha = None
        self.validation = {}  # alpha -> validation MAE (scaled units)

    def _features(self, X):
        last = X[:, -1, :]
        blocks = X.reshape(len(X), X.shape[1] // self.block, self.block, X.shape[2]).mean(axis=2)
        changes = (blocks - last[:, None, :]).reshape(len(X), -1)
        return changes if self.relative_inputs else np.concatenate([last, changes], axis=1)

    @staticmethod
    def _targets(X, y):
        return (y - _last_value(X)).reshape(len(y), -1)

    def fit(self, X, y):
        train, val = validation_split(len(X))
        for alpha in self.alphas:
            model = Ridge(alpha=alpha).fit(self._features(X[train]), self._targets(X[train], y[train]))
            pred = model.predict(self._features(X[val])).reshape(y[val].shape) + _last_value(X[val])
            self.validation[alpha] = float(np.abs(pred - y[val]).mean())
        self.alpha = min(self.validation, key=self.validation.get)
        # refit on all training windows with the chosen alpha
        self.model = Ridge(alpha=self.alpha).fit(self._features(X), self._targets(X, y))
        return self

    def predict(self, X):
        delta = self.model.predict(self._features(X)).reshape(len(X), 30, X.shape[2])
        return (delta + _last_value(X)).astype(np.float32)

    def hyperparameters(self):
        return {"alpha": self.alpha, "block_seconds": self.block,
                "relative_inputs": self.relative_inputs,
                "n_features": self.model.n_features_in_, "alpha_grid": list(self.alphas),
                "validation_mae_per_alpha": self.validation}


# =============================================================================
# Model B: LSTM
# =============================================================================
class _LSTMNet(nn.Module):
    def __init__(self, n_sensors, hidden, layers, dropout, horizon):
        super().__init__()
        self.lstm = nn.LSTM(n_sensors, hidden, num_layers=layers, batch_first=True,
                            dropout=dropout if layers > 1 else 0.0)
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(hidden, horizon * n_sensors)
        self.horizon, self.n_sensors = horizon, n_sensors

    relative_inputs = False

    def forward(self, x):
        seq = x - x[:, -1:, :] if self.relative_inputs else x
        _, (h, _) = self.lstm(seq)            # h: (layers, batch, hidden)
        delta = self.head(self.dropout(h[-1])).view(-1, self.horizon, self.n_sensors)
        return x[:, -1:, :] + delta           # last value + predicted change


@dataclass
class LSTMConfig:
    hidden: int = 64
    layers: int = 1
    dropout: float = 0.2
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    batch_size: int = 32
    max_epochs: int = 300
    patience: int = 25
    # Feed the history as "change relative to the last reading" instead of raw levels.
    # On OP18 the anomalous day has shifted levels (PDI701 ~0.44 vs ~0.16 on the normal
    # day); with raw levels the LSTM forecast badly all run long -> 191 false alarms.
    relative_inputs: bool = True


class LSTMForecaster:
    """Reads the 180 s history in order and predicts the next 30 s of all 11 sensors.

    Training: Adam + MAE loss. Early stopping on the time-ordered validation block
    picks the number of epochs; the model is then retrained on all training windows
    for that many epochs.
    """

    name = "LSTM"

    def __init__(self, config=None):
        self.config = config or LSTMConfig()
        self.best_epochs = None
        self.history = []  # (epoch, train_loss, val_loss)

    def _new_net(self, n_sensors):
        torch.manual_seed(SEED)
        c = self.config
        net = _LSTMNet(n_sensors, c.hidden, c.layers, c.dropout, horizon=30)
        net.relative_inputs = c.relative_inputs
        return net

    def _train(self, X, y, epochs, X_val=None, y_val=None):
        c = self.config
        net = self._new_net(X.shape[2])
        opt = torch.optim.Adam(net.parameters(), lr=c.learning_rate, weight_decay=c.weight_decay)
        loss_fn = nn.L1Loss()
        X_t, y_t = torch.from_numpy(X), torch.from_numpy(y)
        gen = torch.Generator().manual_seed(SEED)

        best, best_epoch, best_state, waited = np.inf, 0, None, 0
        for epoch in range(1, epochs + 1):
            net.train()
            order = torch.randperm(len(X_t), generator=gen)
            total = 0.0
            for i in range(0, len(order), c.batch_size):
                idx = order[i:i + c.batch_size]
                opt.zero_grad()
                loss = loss_fn(net(X_t[idx]), y_t[idx])
                loss.backward()
                opt.step()
                total += loss.item() * len(idx)
            if X_val is None:
                continue
            val = float(loss_fn(self._forward(net, X_val), torch.from_numpy(y_val)))
            self.history.append((epoch, total / len(X_t), val))
            if val < best - 1e-5:
                best, best_epoch, waited = val, epoch, 0
                best_state = {k: v.clone() for k, v in net.state_dict().items()}
            else:
                waited += 1
                if waited >= c.patience:
                    break
        if X_val is not None:
            net.load_state_dict(best_state)
            return net, best_epoch
        return net, epochs

    @staticmethod
    def _forward(net, X):
        net.eval()
        with torch.no_grad():
            return net(torch.from_numpy(np.ascontiguousarray(X, dtype=np.float32)))

    def fit(self, X, y):
        torch.set_num_threads(max(1, torch.get_num_threads()))
        train, val = validation_split(len(X))
        _, self.best_epochs = self._train(X[train], y[train], self.config.max_epochs, X[val], y[val])
        self.net, _ = self._train(X, y, self.best_epochs)
        return self

    def predict(self, X):
        return self._forward(self.net, X).numpy()

    def hyperparameters(self):
        return {**self.config.__dict__, "epochs_after_early_stopping": self.best_epochs,
                "best_validation_mae": min(h[2] for h in self.history)}
