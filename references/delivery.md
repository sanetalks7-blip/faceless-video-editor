# Delivering the finished video

## Default: scripts/publish.py (Drive + Sheets API)
`publish.py check VIDEO --title "Title"`, then `publish.py run VIDEO --title "Title"` uploads to the Drive folder "Faceless Videos", lets anyone with the link view it, and writes the link in the "Video" column right after "Scripts", on the title's row. A dropped upload resumes. Run it in the background. The user asked for public links (2026-12-20); `--private` skips that. YouTube upload was dropped by the user.
- Private files are in `~/.config/faceless-uploader/`, never in the repo.
- The Google app is in "Testing" status, so Google ends the login after 7 days. Then run `publish.py login`; the user signs in and clicks Allow themselves.

The sections below are the manual fallback.

## Google Drive
- If Google Drive for Mac is installed, copying the file into its My Drive folder starts the upload. It is not uploaded until the Drive connector's search finds it: the file showing in Finder proves nothing.
- On 2026-12-20 a 1.9 GB upload never finished that way: the connection kept dropping, the app retried each time, and the upload was then cancelled and the file removed from Drive. On an unsteady connection ask the user to drag the file into drive.google.com in Chrome.
- The browser tools can only upload files under 10 MB.
- Uploaded files are private. Say so if other people use the sheet; don't change sharing without being asked.

## Link in the topic sheet
- The Drive connector can't edit cells: use Chrome. Two Chrome browsers may be connected (ask which), and the sheet may open view-only in the first account: try `/u/1/` in the address.
- Put the link in the first free column right of the script, on the same row, with a "Final video" heading. Never overwrite a filled cell.
- Watch for "Saving..." after clicks that should not change anything; undo once if it appears, and check the row.
