# English academic site

Address: https://yusuferdemtunc.github.io/en (repository name: `en`)
Turkish counterpart: https://yusuferdemtunc.github.io (repository name: `yusuferdemtunc.github.io`)

## Structure

1. `data/site.yaml`: personal details and site language (`dil: en`).
2. `data/publications.yaml`: all publications. Identical to the file in the Turkish repository.
3. `content/ozetler/<slug>.md`: English extended abstract of each work. Visible once `durum: yayinda` is set.
4. `build.py`: builds the site. Identical to the file in the Turkish repository.

## Setup (once)

1. Create a public repository named `en` on GitHub and upload the contents of this folder.
2. Settings > Pages > Source: select "GitHub Actions".
3. Add the site to Google Search Console and submit `sitemap.xml`.

Local preview: `pip install pyyaml markdown && python build.py --taslak`
