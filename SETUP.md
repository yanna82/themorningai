# The Morning AI: go-live steps

## 1. GitHub (5 min)
1. Create a new public repo named `themorningai` under yanna82.
2. Upload `index.html`, `CNAME`, and an empty `archive/index.html` (or push this folder).
3. Repo Settings > Pages > Deploy from branch > `main` / root.
4. In Pages, set custom domain to `themorningai.com` and tick Enforce HTTPS once it is available.

## 2. Hostinger DNS (5 min)
In hPanel > Domains > themorningai.com > DNS / Nameservers, set:

| Type  | Name | Value                 |
|-------|------|-----------------------|
| A     | @    | 185.199.108.153       |
| A     | @    | 185.199.109.153       |
| A     | @    | 185.199.110.153       |
| A     | @    | 185.199.111.153       |
| CNAME | www  | yanna82.github.io     |

Delete any existing parking A or CNAME records for @ and www first. DNS can take up to a few hours.

## 3. Subscribe button
Replace the Subscribe link in `index.html` with your Beehiiv subscribe URL.
