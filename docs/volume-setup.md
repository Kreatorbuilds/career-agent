# Create the encrypted volume

You do these steps yourself. Do not share the password with Claude.

1. Open the Terminal app and run this command:

   ```bash
   hdiutil create -size 2g -type SPARSEBUNDLE -fs APFS -encryption AES-256 -volname CareerAgentData ~/CareerAgentData.sparsebundle
   ```

2. Enter a strong password when asked, then enter it again. Save it in your password manager. **If
   you lose the password, the data cannot be recovered.**
3. Confirm that it is encrypted. This command must show `encrypted: YES`:

   ```bash
   hdiutil isencrypted ~/CareerAgentData.sparsebundle
   ```

4. In Finder, open your home folder and double-click `CareerAgentData.sparsebundle`. Enter the
   password and leave "Remember password" unticked. The volume appears in the Finder sidebar.
5. Eject the volume with the eject button in the sidebar.
6. Tell Claude that the volume exists and is ejected.

The file can grow to 2 GB. Keep it out of this repo and out of cloud-synced folders such as
OneDrive, and include it in your backups.

Do not rename the volume. The build guard and sandbox look for the name `CareerAgentData`.

## Before every build session
Eject the volume, then open Terminal and run:

```bash
cd ~/dev/career-agent && claude --strict-mcp-config
```
