"""Write the winget manifests for one release of Synvox.

    python installer/winget/make_manifests.py path/to/Synvox-Invoice-Extractor-Setup-2.2.0.exe out/

The release job runs this and keeps the result as the "winget-manifests" artifact. To submit it, on Windows:

    winget install wingetcreate
    wingetcreate submit --prtitle "New package: Synvox.InvoiceExtractor version <version>" <folder>
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "1.28.0"
ID = "Synvox.InvoiceExtractor"
REPO = "https://github.com/lipezwx/SynvoX"


def manifests(version, installer, sha256):
    head = f"# yaml-language-server: $schema=https://aka.ms/winget-manifest.{{}}.{SCHEMA}.schema.json\n\n" \
           f"PackageIdentifier: {ID}\nPackageVersion: {version}\n"
    tail = f"ManifestVersion: {SCHEMA}\n"
    return {
        f"{ID}.yaml": head.format("version") + "DefaultLocale: en-US\nManifestType: version\n" + tail,
        f"{ID}.installer.yaml": head.format("installer") + f"""\
InstallerLocale: en-US
Platform:
- Windows.Desktop
MinimumOSVersion: 10.0.17763.0
InstallerType: inno
Scope: user
InstallModes:
- interactive
- silent
- silentWithProgress
UpgradeBehavior: install
ProductCode: '{{6F0D2C7A-5B1E-4C39-9A6E-2D8B7A41C5F3}}_is1'
Installers:
- Architecture: x64
  InstallerUrl: {REPO}/releases/download/v{version}/{installer}
  InstallerSha256: {sha256}
ManifestType: installer
""" + tail,
        f"{ID}.locale.en-US.yaml": head.format("defaultLocale") + f"""\
PackageLocale: en-US
Publisher: Synvox
PublisherUrl: https://github.com/lipezwx
PublisherSupportUrl: {REPO}/issues
PackageName: Synvox Invoice Extractor
PackageUrl: {REPO}
License: MIT
LicenseUrl: {REPO}/blob/main/LICENSE
ShortDescription: Reads Brazilian invoices and boletos from PDF and keeps your bills, income and balance
Description: |-
  Drop a PDF and Synvox fills in the supplier, amounts, taxes and due dates, then checks them against the barcode and
  the check digits. Bills, income and balance live in two separate spaces, company and personal, with a forecast for
  the rest of the month. In Portuguese or English. It works offline with no account; a cloud AI reader is optional.
Moniker: synvox
Tags:
- bills
- boleto
- finance
- invoice
- nfe
- ocr
- pdf
ReleaseNotesUrl: {REPO}/releases/tag/v{version}
ManifestType: defaultLocale
""" + tail,
        f"{ID}.locale.pt-BR.yaml": head.format("locale") + """\
PackageLocale: pt-BR
ShortDescription: Lê notas fiscais e boletos em PDF e organiza contas a pagar, receitas e saldo
Description: |-
  Solte um PDF e o Synvox preenche fornecedor, valores, impostos e vencimentos, e confere tudo pelo código de barras e
  pelos dígitos verificadores. Contas, receitas e saldo ficam em dois espaços separados, empresa e pessoal, com a
  previsão até o fim do mês. Em português ou inglês. Funciona offline e sem conta; o leitor com IA na nuvem é opcional.
ManifestType: locale
""" + tail,
    }


def main(installer, out):
    version = re.search(r'__version__ = "(.+?)"', (ROOT / "src" / "synvox_invoice" / "__init__.py").read_text(encoding="utf-8"))[1]
    sha256 = hashlib.sha256(installer.read_bytes()).hexdigest().upper()
    out.mkdir(parents=True, exist_ok=True)
    for name, text in manifests(version, installer.name, sha256).items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"{ID} {version}: manifests in {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
