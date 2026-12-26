"""Shared look of the workspace: styles, mascot and page headers."""

import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import matplotlib.pyplot as plt
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "web" / "static" / "img"
FONT = ROOT / "web" / "static" / "fonts" / "archivo.woff2"


@lru_cache(maxsize=None)
def _data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def tapper(mood: str = "idle", width: int = 120) -> str:
    """The mascot as an <img>. Moods: idle, listen, happy, alarm, sleep, puzzled."""
    src = _data_uri(IMAGES / f"tapper-{mood}.svg", "image/svg+xml")
    return f'<img class="tapper" src="{src}" width="{width}" alt="">'


def apply():
    css = (ROOT / "assets" / "styles" / "custom.css").read_text(encoding="utf-8")
    font = (f"@font-face{{font-family:Archivo;src:url({_data_uri(FONT, 'font/woff2')}) format('woff2');"
            "font-weight:100 900;font-stretch:62% 125%}")
    st.markdown(f"<style>{font}{css}</style>", unsafe_allow_html=True)
    plt.rcParams.update({
        "axes.prop_cycle": plt.cycler(color=["#1F5F86", "#EFA91A", "#BD2C1A", "#0B7A52"]),
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#F4F8F9", "axes.titleweight": "bold",
    })


def brand():
    mark = _data_uri(IMAGES / "mark.svg", "image/svg+xml")
    st.sidebar.markdown(
        f'<div class="rail-brand"><img src="{mark}" width="40" alt=""><span>Railway<br>Crack Detection</span></div>',
        unsafe_allow_html=True)


def page_header(title: str, text: str, mood: str = "idle"):
    st.markdown(
        f'<div class="rail-head"><div><h1>{escape(title)}</h1><p>{escape(text)}</p></div>{tapper(mood)}</div>',
        unsafe_allow_html=True)


def message(title: str, text: str, mood: str, kind: str = "plain"):
    """A panel with the mascot: empty states, verdicts and notices."""
    st.markdown(
        f'<div class="rail-msg {kind}">{tapper(mood, 104)}<div><strong>{escape(title)}</strong>'
        f'<p>{escape(text)}</p></div></div>', unsafe_allow_html=True)
