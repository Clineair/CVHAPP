"""Open a PDF without replacing the CVHAPP page.

iPhone Safari, and the Home Screen icon (standalone, no browser chrome),
treat a normal download as a visit to the PDF. The system PDF screen
replaces the app, and there is no back button.

A link with target="_blank" and no download attribute is handed to a new
tab, or to Safari when the app is a Home Screen icon. This page stays
where it is, so the Streamlit session is still here when they come back.
The download attribute is omitted on purpose: iOS ignores it for PDFs and
navigates the current page instead.
"""

from __future__ import annotations

import base64
import html

PDF_OPEN_HINT = "Opens in a new tab. Swipe or tap Done to return."
PDF_NEW_TAB_HINT = "Opens in a new tab. Tap Done or close to return."


def pdf_data_url(data):
    payload = base64.b64encode(data or b"").decode("ascii")
    return "data:application/pdf;base64," + payload


def pdf_anchor(href, filename, label="Download PDF"):
    """A new-tab link. No download attribute, so iPhone does not replace this page."""
    name = html.escape(filename or "download.pdf", quote=True)
    text = html.escape(label or "Download PDF")
    safe_href = html.escape(href or "", quote=True)
    return (
        '<a href="' + safe_href + '" target="_blank" rel="noopener noreferrer" '
        'type="application/pdf" title="' + name + '" '
        'style="display:block;box-sizing:border-box;width:100%;text-align:center;'
        'background:#c41230;color:#ffffff;padding:0.65rem 1rem;border-radius:0.5rem;'
        'text-decoration:none;font-weight:600;">' + text + "</a>"
    )


def pdf_link_markup(data, filename, label="Download PDF"):
    """An anchor that leaves this page in place on iOS Safari and standalone."""
    return pdf_anchor(pdf_data_url(data), filename, label)


def pdf_blob_page(data, filename, label):
    """A button that opens the PDF from this page, not from a /media/ address.

    Streamlit Cloud answers a missing /media/ file with a white page that only
    says File not found. On a home-screen iPhone that page replaces the app.
    The bytes stay in the button. A tap builds a blob and opens it in a new tab.
    """
    payload = base64.b64encode(data or b"").decode("ascii")
    text = html.escape(label or "Download PDF")
    return (
        "<!DOCTYPE html><html><body style='margin:0;font-family:sans-serif;'>"
        "<button id='cvhpdf' type='button' style='display:block;box-sizing:border-box;"
        "width:100%;text-align:center;background:#c41230;color:#ffffff;"
        "padding:0.65rem 1rem;border:0;border-radius:0.5rem;font-weight:600;"
        "font-size:1rem;'>" + text + "</button>"
        "<script>"
        "document.getElementById('cvhpdf').addEventListener('click', function () {"
        "var raw = atob('" + payload + "');"
        "var bytes = new Uint8Array(raw.length);"
        "for (var i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);"
        "var url = URL.createObjectURL(new Blob([bytes], {type: 'application/pdf'}));"
        "var opened = window.open(url, '_blank');"
        "if (!opened) {"
        "var link = document.createElement('a');"
        "link.href = url; link.target = '_blank'; link.rel = 'noopener';"
        "document.body.appendChild(link); link.click();"
        "}"
        "});"
        "</script></body></html>"
    )


def pdf_preview_markup(data):
    href = pdf_data_url(data)
    return (
        '<iframe src="' + href + '" title="PDF preview" width="100%" height="480" '
        'style="border:1px solid #999;background:#fff;"></iframe>'
    )


def apply_home(state):
    """Return to the Pilot home. Batch sheet and other saved pages stay in the session."""
    state["current_mode"] = "Pilot"
    state["selected_heli"] = None


def show_pdf_file_button(data, filename, label="Download PDF", *, key):
    """Open the PDF in a new tab so this page, including a home-screen app, stays put."""
    import streamlit as st

    st.iframe(pdf_blob_page(data, filename, label), height=52, alt=label or "Download PDF")
    st.caption(PDF_NEW_TAB_HINT)
    st.download_button(
        "Save PDF",
        data=data or b"",
        file_name=filename or "download.pdf",
        mime="application/pdf",
        key=str(key) + "_save",
        use_container_width=True,
        on_click="ignore",
    )


def show_pdf_download(data, filename, label="Download PDF", *, preview=True, home=False, home_key="pdf_open_home"):
    """Link, the iPhone hint, an in-page preview, and an optional Home button."""
    import streamlit as st

    st.markdown(pdf_link_markup(data, filename, label), unsafe_allow_html=True)
    st.caption(PDF_OPEN_HINT)
    if home and st.button("Home", key=home_key, use_container_width=True):
        apply_home(st.session_state)
        st.rerun()
    if preview:
        with st.expander("View PDF"):
            st.caption("This preview stays in the app.")
            st.markdown(pdf_preview_markup(data), unsafe_allow_html=True)
