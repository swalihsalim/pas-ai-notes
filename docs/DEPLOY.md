# Put PAS-AI Notes online

This uses the free plans of Neon (database) and Vercel (website). Do the steps in order. Never paste a key, password or database address into a chat, a commit or a screenshot.

## 1. Save the code on GitHub

```powershell
git add .
git status
```

Check that `.env`, `report/` and `pas_ai_notes.db` are **not** in the list. Then:

```powershell
git commit -m "Finish PAS-AI Notes"
git push
```

## 2. Create the database on Neon

1. Sign in at [neon.com](https://neon.com) and create a project on the **Free** plan.
2. Choose the **Singapore** region. It matches `sin1` in `vercel.json`, so the app and database are close together.
3. Click **Connect** and copy the connection string. It starts with `postgresql://`.

If Neon says to use the Vercel integration, create the database in Vercel instead: **Storage → Create Database → Neon**, Singapore region, **Free** plan. Don't connect it to a project. Then copy the value of `DATABASE_URL` from the database's page.

## 3. Create the online accounts

Your PC's accounts are not copied, so make new ones. This command asks for the Neon address without saving it in your command history:

```powershell
$env:DATABASE_URL = Read-Host "Paste the Neon address"
```

```powershell
.venv\Scripts\python -m scripts.create_users
```

It must say `Database: postgresql`. If it says `sqlite`, stop and repeat the first command. Choose strong passwords that you don't use anywhere else. Then clear the address, so your PC goes back to its own database:

```powershell
Remove-Item Env:DATABASE_URL
```

## 4. Create the project on Vercel

1. In [Vercel](https://vercel.com), choose **Add New → Project** and import `pas-ai-notes` from GitHub.
2. Leave the build settings as they are. Vercel finds Flask by itself.
3. Before deploying, add these **Environment Variables** for **Production**:

| Name | Value |
|---|---|
| `AI_BASE_URL` | the same as in your `.env` |
| `AI_MODEL` | the same as in your `.env` |
| `AI_API_KEY` | your NVIDIA key |
| `AI_THINKING` | `off` |
| `SECRET_KEY` | a **new** random value, not the one in `.env` |
| `DATABASE_URL` | the Neon address |

To make a new `SECRET_KEY`:

```powershell
.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
```

4. Click **Deploy**.

## 5. Check the live site

- [ ] The homepage and sample quiz open in a private window.
- [ ] A wrong password is refused and the right one works.
- [ ] A note from pasted text is made and saved.
- [ ] A note from a small PDF shows page numbers.
- [ ] After you log out, the note's address asks for login.
- [ ] The site works on your phone.

## If something goes wrong

| Problem | What to do |
|---|---|
| "Internal Server Error" or a crash page | In Vercel, open **Logs**. A missing setting is named there |
| Login shows "Something went wrong" | The tables are missing or `DATABASE_URL` is wrong. Repeat step 3 |
| "The AI service rejected the API key" | Check `AI_API_KEY` in Vercel |
| You changed a setting but nothing happened | Settings apply to new deployments. Choose **Redeploy** |

After this, every `git push` to `main` updates the site.
