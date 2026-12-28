# CVHAPP

## Checklists

**Checklists** is a Home button on the home page grid, next to Saved Batch Sheets. It also sits on the Pilot home page under Saved Batch Sheets. It opens every checklist in one place:

- Job Type: Forestry, Mt. Vernon, Seeding, Local Spraying, BNSF HELI2 Spray, Survey
- Emergency Response
- WSDA Inspection (same yearly save, PDF, and check state as Yearly Items)

The Driver page still has a **Checklists** shortcut to the job-type lists. The **Emergency** header button still opens the Emergency Response Checklist in one tap. Yearly Items still opens the WSDA Inspection form.

## Streamlit secrets

Add secrets in Streamlit Cloud under **App settings > Secrets**. Paste a TOML block. Do not commit key values.

Heli2's Ecowitt station (GW2000B hub, WS90 array) fills the BNSF weather log when these three names are set. If `ECOWITT_MAC_HELI2` is left out, the app uses `7C:D5:44:13:FF:0B`. If the two keys are missing, the log keeps using the nearest weather.

```toml
ECOWITT_APPLICATION_KEY = "paste-application-key"
ECOWITT_API_KEY = "paste-api-key"
ECOWITT_MAC_HELI2 = "7C:D5:44:13:FF:0B"
```
