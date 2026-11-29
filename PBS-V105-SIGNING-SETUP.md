# PBS CleanYourTV v1.0.5 — signing setup

The v1.0.5 workflow intentionally does not run until the permanent signing keys have been added.

## 1. Create the eight repository Actions secrets

Download the private signing bundle supplied in this ChatGPT conversation:
`PBS-CleanYourTV-v1.0.5-Signing-Secrets-PRIVATE.zip`.

Open `GITHUB_SECRETS.txt` inside it. For every section, use the text in square brackets as the GitHub secret name and the next line as its value.

Add these repository secrets at:
https://github.com/feriyanto80/Tes1/settings/secrets/actions

- `PBS_MANAGER_KEYSTORE_B64`
- `PBS_MANAGER_KEYSTORE_PASSWORD`
- `PBS_MANAGER_KEY_ALIAS`
- `PBS_MANAGER_KEY_PASSWORD`
- `PBS_LAUNCHER_KEYSTORE_B64`
- `PBS_LAUNCHER_KEYSTORE_PASSWORD`
- `PBS_LAUNCHER_KEY_ALIAS`
- `PBS_LAUNCHER_KEY_PASSWORD`

Do not commit the keystore files or secret values to the repository. Keep the ZIP and JKS files in a secure backup. Never regenerate these keys after the first release.

## 2. Set the readiness variable

Open Settings → Secrets and variables → Actions → Variables and create:

- Name: `PBS_V105_SIGNING_READY`
- Value: `true`

The workflow skips the build until this variable is set, so it will not create an incorrectly signed APK.

## 3. Build and monitor

After the secrets and variable are saved, tell the PBS CleanYourTV assistant that signing setup is complete. A new commit will trigger the v1.0.5 workflow, then the APK artifact will be checked for package IDs, signatures, embedded launcher assets, ZIP integrity and SHA-256.

## One-time migration from v1.0.4

The v1.0.4 signing key was generated on an ephemeral GitHub runner and was not retained. The private key cannot be recovered from the public certificate inside the APK. Therefore v1.0.5 cannot be installed as an in-place update over v1.0.4. A one-time migration is unavoidable for the Manager and the TV launcher. Once v1.0.5 is installed, subsequent releases use these same permanent keys and can update in place without uninstalling.

The v1.0.5 Manager will grant the PBS launcher overlay, location, media-audio and exact-alarm permissions through the already paired ADB session after a successful launcher setup. Firmware may still reject individual app-ops or grants; the run log records the actual result.
