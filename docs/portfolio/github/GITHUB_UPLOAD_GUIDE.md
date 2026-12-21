# Upload guide

Nothing has been pushed. These are the steps for when you decide to publish.

## Before the first commit

1. **Choose a licence.** `pyproject.toml` says MIT, but there is no `LICENSE` file yet. Add one with your name.
2. **Check your identity.** The commit email becomes public. GitHub offers a no-reply address under Settings > Emails.
3. **Review the reports.** `reports/` contains the path `D:\OTShield`, your Windows version and test times. No user name or
   credentials were found in the delivered text files.

## Commands

```powershell
git init -b main
```

```powershell
git add .
```

```powershell
git status
```

Check that `.venv`, `logs`, `data/backups`, `data/database` and `media/work` are not listed. Then:

```powershell
git commit -m "OTShield v1.0.0"
```

Create an empty repository on GitHub, then replace the address below with yours:

```powershell
git remote add origin https://github.com/YOUR-NAME/otshield.git
```

```powershell
git push -u origin main
```

`final_delivery/` is ignored by Git because it only holds copies. Attach the video to a GitHub release instead of
committing it.
