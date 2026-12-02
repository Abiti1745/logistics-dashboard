# Logistics Operations Dashboard

## Run locally

Install the dependencies and start Streamlit:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app loads `Logistics Report - Oct.xlsx` when it is beside `app.py`, or uses
`New_Logistics_Report.xlsx` as a fallback. If neither file is present, the app
asks for an `.xlsx` upload.

## Deploy

1. Create a **private** GitHub repository and add `app.py`, `requirements.txt`,
   `.gitignore`, and this README.
2. Keep the logistics workbooks out of GitHub. They are ignored by `.gitignore`.
3. Connect the repository to Streamlit Community Cloud and select `app.py` as
   the app entry point.
4. Keep the app private and invite only approved users in its Sharing settings.
   A Streamlit Community Cloud app deployed from a private repository is private
   by default; confirm the setting before sharing its URL. See the
   [Streamlit access-control guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app).
   Confirm your organization permits hosting this data with the chosen provider.
5. In the app's Streamlit secrets, set an administrator password:

   ```toml
   ADMIN_PASSWORD = "replace-with-a-strong-unique-password"
   ```

   This password unlocks the dashboard's Validation tab; it does not replace
   the hosting platform's access controls.

## Loading the workbook on a hosted deployment

By default the app looks for `Logistics Report - Oct.xlsx` (or
`New_Logistics_Report.xlsx`) beside `app.py`, and falls back to an upload
prompt when neither is present. To load the workbook automatically without
committing it to the repository, host the `.xlsx` somewhere reachable by a
direct download link and set:

```toml
WORKBOOK_URL = "https://example.com/path/to/Logistics Report - Oct.xlsx"
```

in the app's Streamlit secrets (or as the `WORKBOOK_URL` environment
variable). The app downloads it at startup; if the download fails or the URL
is unset, the upload prompt is shown instead. The workbook is never written
back to the repository or saved to a project file.

## Bidirectional sync (VS Code <-> cloud agent)

This repository is the shared hub. Both sides push/pull through `main`.

**Cloud agent -> VS Code:** the agent commits to `main` via the GitHub
integration. In VS Code, run `git pull` to get those changes.

**VS Code -> cloud agent:** commit and push to `main` from VS Code. Then in
the cloud workspace run:

```bash
./sync_from_github.sh
```

The script fetches `origin/main`, shows what changed, and (after confirmation)
updates the local files to match GitHub. Untracked files (workbooks, `.env`)
are never touched.

For the VS Code side, clone once:

```bash
git clone https://github.com/Abiti1745/logistics-dashboard.git
cd logistics-dashboard
```

Then use normal `git pull` / `git commit` / `git push`.
