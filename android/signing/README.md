# Sideload signing key

`pargar-sideload.jks` (PKCS12, alias `pargar`, password `pargar-sideload`) signs the APKs that CI attaches to GitHub releases.

It is **deliberately public**, like Android's debug key: it only makes every release carry the same signature, so a new APK installs over the old one and keeps the journal. It does not prove who built the APK. Download Pargar only from this repository's releases.

To sign with a private key instead, add the repository secrets `ANDROID_KEYSTORE_B64` (base64 of a keystore), `ANDROID_KEYSTORE_PASSWORD` and optionally `ANDROID_KEY_ALIAS`; the workflow then uses them. Switching keys means users must uninstall once (export the journal to CSV first).
