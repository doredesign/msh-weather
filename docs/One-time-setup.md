# One-time setup (Peter)

What has to exist outside the repo before the refresh can run and the site can go live, in order. Every command runs from any folder. Nothing here is run by Claude: each one changes an account. Values go through 1Password and never into a file, a chat or a commit.

## 1. The R2 bucket

```zsh
cd /Users/peter/personal/msh-weather && npx wrangler r2 bucket create msh-weather-data
```

`wrangler.jsonc` pins the account, so the bucket lands in the one that holds nodecreek.com.

## 2. The token the refresh uploads with

In the Cloudflare dashboard: R2 → Manage API tokens → Create API token. Permission **Object Read & Write**, applied to **the `msh-weather-data` bucket only**, no expiry or a year. It shows an access key ID and a secret access key once. Store both:

```zsh
read -rs 'KEY_ID?R2 access key ID: ' && echo && \
read -rs 'SECRET?R2 secret access key: ' && echo && \
op item create --vault nodecreek --category "Password" --title msh-weather-r2 \
  "access_key_id[password]=$KEY_ID" \
  "secret_access_key[password]=$SECRET"; unset KEY_ID SECRET
```

## 3. The Claude API key

In the Anthropic Console: create a workspace `msh-weather`, set its monthly spend limit (plan 01 suggests $5), and create an API key in it. Store it:

```zsh
read -rs 'KEY?Anthropic API key: ' && echo && \
op item create --vault nodecreek --category "Password" --title msh-weather-anthropic \
  "api_key[password]=$KEY"; unset KEY
```

## 4. The GitHub environments, secrets and variables

Two environments, each usable only from `main`: `notes` holds the Claude key and is used by the one notes step; `r2` holds the upload token and is used by the one upload job. Secrets are piped from 1Password, so they never appear in a command line.

```zsh
for ENV_NAME in notes r2; do gh api -X PUT repos/doredesign/msh-weather/environments/$ENV_NAME -F "deployment_branch_policy[protected_branches]=false" -F "deployment_branch_policy[custom_branch_policies]=true" && gh api -X POST repos/doredesign/msh-weather/environments/$ENV_NAME/deployment-branch-policies -f name=main -f type=branch; done
op read "op://nodecreek/msh-weather-anthropic/api_key" | gh secret set ANTHROPIC_API_KEY --env notes --repo doredesign/msh-weather
op read "op://nodecreek/msh-weather-r2/access_key_id" | gh secret set R2_ACCESS_KEY_ID --env r2 --repo doredesign/msh-weather
op read "op://nodecreek/msh-weather-r2/secret_access_key" | gh secret set R2_SECRET_ACCESS_KEY --env r2 --repo doredesign/msh-weather
gh variable set CLOUDFLARE_ACCOUNT_ID --repo doredesign/msh-weather --body a28dd18645bab3aec6962d757b0fe84f
gh variable set CLAUDE_MODEL --repo doredesign/msh-weather --body claude-haiku-5-5
```

The account ID is not a secret (it is in `wrangler.jsonc`); the workflow builds the R2 endpoint from it.

## 5. First run, then the first deploy

Push first, so the workflow file is on `main`. Then run the refresh once by hand and watch it:

```zsh
gh workflow run refresh --repo doredesign/msh-weather
gh run watch --repo doredesign/msh-weather $(gh run list --repo doredesign/msh-weather --workflow refresh --limit 1 --json databaseId --jq '.[0].databaseId')
```

When all three jobs pass, the bucket holds `data.json` and `forecast.json`. Check the run log shows the key only as `***`, then deploy the site:

```zsh
cd /Users/peter/personal/msh-weather && npm run deploy
```

Deploying before the first run works, but the page shows its "couldn't load" message until the bucket has data. The hostname `msh-weather.nodecreek.com` must have no DNS record of its own before the first deploy; Cloudflare creates it.
