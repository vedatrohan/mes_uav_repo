"""Sidebar panel to save, load, import and export design configurations."""
import re

import streamlit as st

from uav.config import MESSAGE_KEY, apply_config, config_to_json, export_config, list_presets, parse_config

_LIBRARY = "saved_configs"
_MESSAGE = MESSAGE_KEY


def _set_message(level, text, notes=()):
    st.session_state[_MESSAGE] = (level, text, list(notes))


def _current_name():
    return (st.session_state.get("cfg_name") or "").strip() or "UAV configuration"


def _save_to_library():
    name = _current_name()
    st.session_state.setdefault(_LIBRARY, {})[name] = export_config(name)
    _set_message("success", f"Saved **{name}** in this session.")


def _load(cfg, source):
    notes = apply_config(cfg)
    if cfg.get("name"):
        st.session_state["cfg_name"] = cfg["name"]
    _set_message("success", f"Loaded **{cfg.get('name') or source}**.", notes)


def _load_from_library():
    name = st.session_state.get("cfg_library_choice")
    cfg = st.session_state.get(_LIBRARY, {}).get(name)
    if cfg:
        _load(cfg, name)


def _delete_from_library():
    name = st.session_state.get("cfg_library_choice")
    st.session_state.get(_LIBRARY, {}).pop(name, None)
    _set_message("info", f"Deleted **{name}** from this session.")


def _load_from_file():
    upload = st.session_state.get("cfg_upload")
    if upload is None:
        _set_message("error", "Choose a configuration file first.")
        return
    try:
        cfg = parse_config(upload.getvalue().decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        _set_message("error", f"Could not load {upload.name}: {e}")
        return
    _load(cfg, upload.name)


def _load_preset():
    path = list_presets().get(st.session_state.get("cfg_preset_choice"))
    if path is None:
        return
    try:
        cfg = parse_config(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        _set_message("error", f"Could not load preset {path.name}: {e}")
        return
    _load(cfg, path.stem)


def _file_name(name):
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "uav_configuration"
    return f"{slug}.json"


def render():
    with st.sidebar.expander("Configurations", expanded=False):
        # Cleared at the end of a complete run (app.py), so it survives the automatic reruns after loading.
        message = st.session_state.get(_MESSAGE)
        st.session_state["config_message_shown"] = message
        if message:
            level, text, notes = message
            getattr(st, level)(text)
            if notes:
                st.warning("Some values were adjusted:\n\n" + "\n".join(f"- {n}" for n in notes))

        st.text_input(
            "Configuration name", key="cfg_name", placeholder="UAV configuration",
            help="Name used when saving in this session and for the downloaded file.",
        )

        name = _current_name()
        st.download_button(
            "Download current configuration (.json)",
            data=config_to_json(export_config(name)),
            file_name=_file_name(name),
            mime="application/json",
            use_container_width=True,
            help="Saves every input, the motor and propeller selection, custom speeds and mission segments to a file.",
        )

        st.file_uploader(
            "Load a configuration file", type=["json"], key="cfg_upload",
            help="Replaces every input on the page with the values in the file.",
        )
        st.button("Load file", on_click=_load_from_file, use_container_width=True)

        st.markdown("---")
        st.caption("Session library: quick switching between variants. It is cleared when the page is reloaded; "
                   "download a file to keep a configuration.")
        st.button("Save current in session", on_click=_save_to_library, use_container_width=True)
        library = st.session_state.get(_LIBRARY, {})
        if library:
            st.selectbox("Saved in this session", list(library), key="cfg_library_choice",
                         help="Loading replaces every input on the page with the saved values.")
            c1, c2 = st.columns(2)
            c1.button("Load", on_click=_load_from_library, use_container_width=True, key="cfg_library_load")
            c2.button("Delete", on_click=_delete_from_library, use_container_width=True, key="cfg_library_delete")

        presets = list_presets()
        if presets:
            st.markdown("---")
            st.caption("Team presets: files in the repository's configs/ folder.")
            st.selectbox("Preset", list(presets), key="cfg_preset_choice",
                         help="Loading a preset replaces every input on the page with the values in that file.")
            st.button("Load preset", on_click=_load_preset, use_container_width=True)
