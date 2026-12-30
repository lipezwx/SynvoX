# Publishing Synvox in app stores

Everything starts from a release: bump `__version__` in `src/synvox_invoice/__init__.py` (and `version` in
`pyproject.toml`), add it at the top of `CHANGELOG.md` and push to `main`. The *Build* workflow publishes the
installers and keeps the store packages as artifacts (Actions → the run → *Artifacts*, at the bottom of the page).

| Store | Reaches | Cost | What you send |
|---|---|---|---|
| **Microsoft Store** | Windows 10 and 11 | Free for individuals | `microsoft-store` artifact (`.msix`) |
| **winget** | Windows, from the terminal and tools built on it | Free | `winget-manifests` artifact |
| **Snap Store** | Ubuntu's App Center, any distro with snapd | Free | Uploaded by the workflow, see below |

## Microsoft Store

Once:

1. Open an **individual** developer account from <https://storedeveloper.microsoft.com> with a personal Microsoft
   account. It is free; Microsoft checks an ID document and a selfie. One account covers all your apps.
2. In Partner Center choose *New product → MSIX or PWA app* and reserve the name **Synvox Invoice Extractor**.
3. *Product identity* shows three values. Save them on GitHub under *Settings → Secrets and variables → Actions →
   Variables* as `MSSTORE_IDENTITY_NAME`, `MSSTORE_PUBLISHER` and `MSSTORE_PUBLISHER_NAME`.

For each version: upload the `.msix` in *Packages*. Microsoft signs it, hosts it and updates people. When it asks why
the app needs `runFullTrust`: *it is a desktop app that reads the PDFs the user chooses and saves a spreadsheet where
the user says*. Answer *yes* when asked if the app handles personal information (invoices, with the cloud reader on)
and give <https://github.com/lipezwx/SynvoX/blob/main/PRIVACY.md> as the privacy policy.

## winget

On Windows, with the `winget-manifests` artifact unzipped:

```powershell
winget install wingetcreate
winget validate --manifest .\winget-manifests
wingetcreate submit --prtitle "New package: Synvox.InvoiceExtractor version 2.2.0" .\winget-manifests
```

It signs in to GitHub and opens the pull request for you. Microsoft's bot then asks you to accept their contributor
agreement, once. Later versions: `wingetcreate update Synvox.InvoiceExtractor --version <v> --urls <installer url> --submit`.

## Snap Store

Once: create an account on <https://snapcraft.io>, then

```sh
snapcraft login
snapcraft register synvox-invoice-extractor      # a person at Canonical reviews new names; say what the app is
snapcraft export-login --snaps=synvox-invoice-extractor --channels=edge \
  --acls=package_access,package_push,package_update,package_release creds.txt
```

Save the contents of `creds.txt` as the repository secret `SNAPCRAFT_STORE_CREDENTIALS` and delete the file. Every
release then lands in `edge`; try it (`sudo snap install synvox-invoice-extractor --edge`) and promote it to `stable`
on <https://snapcraft.io/synvox-invoice-extractor/releases>.
