"""Parts shared by both dashboard sections: chart config, page header with theme button."""
import streamlit as st
import streamlit.components.v1 as components

# no toolbar and no zooming with the mouse wheel (scrolling over a chart scrolls the page)
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}


def toggle_theme():
    """Switch between light and dark mode.

    Streamlit has no public API for this, so the theme option is changed directly and the
    page is reloaded, which makes the browser pick up the new theme. The charts
    (theme="streamlit") follow automatically. Note: the option is shared by everyone
    using this Streamlit server, which is fine for a dashboard run locally.
    """
    dark = st._config.get_option("theme.base") == "dark"
    st._config.set_option("theme.base", "light" if dark else "dark")
    st.session_state.reload_page = True


def page_header(title, caption):
    """Title and caption on the left, light/dark button on the right."""
    title_col, theme_col = st.columns([12, 1], vertical_alignment="center")
    with title_col:
        st.title(title)
        st.caption(caption)
    with theme_col:
        is_dark = st._config.get_option("theme.base") == "dark"
        st.button(
            "", icon=":material/light_mode:" if is_dark else ":material/dark_mode:",
            help="Switch to light mode" if is_dark else "Switch to dark mode",
            on_click=toggle_theme, key="theme_button",
        )
    if st.session_state.pop("reload_page", False):
        components.html("<script>window.parent.location.reload()</script>", height=0)
