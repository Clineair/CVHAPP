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


def pdf_data_url(data):
    payload = base64.b64encode(data or b"").decode("ascii")
    return "data:application/pdf;base64," + payload


def pdf_link_markup(data, filename, label="Download PDF"):
    """An anchor that leaves this page in place on iOS Safari and standalone."""
    href = pdf_data_url(data)
    name = html.escape(filename or "download.pdf", quote=True)
    text = html.escape(label or "Download PDF")
    return (
        '<a href="' + href + '" target="_blank" rel="noopener noreferrer" '
        'type="application/pdf" title="' + name + '" '
        'style="display:block;box-sizing:border-box;width:100%;text-align:center;'
        'background:#c41230;color:#ffffff;padding:0.65rem 1rem;border-radius:0.5rem;'
        'text-decoration:none;font-weight:600;">' + text + "</a>"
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
    """Offer the PDF as a file button.

    A data: link does not open on iPhone Safari, so the report looks like it
    never loads. This button serves the file from the app. on_click ignore
    keeps the page from rerunning and cancelling the download.
    """
    import streamlit as st

    st.download_button(
        label or "Download PDF",
        data=data or b"",
        file_name=filename or "download.pdf",
        mime="application/pdf",
        key=key,
        type="primary",
        use_container_width=True,
        on_click="ignore",
    )
    st.caption("Tap to download the PDF. On iPhone, open the file, then come back to this page.")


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
