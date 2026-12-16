# friebelfencing.com

Static site for Friebel Fencing, LLC.

- `content/*.json` holds all the words, prices, towns and photo lists. The owner edits these through Pages CMS (https://app.pagescms.org); `.pages.yml` sets up the editor.
- `photos/` holds the images. Uploads from the editor land here.
- `build.py` turns the content into the HTML pages in `site/` (Python 3, standard library only).
- `vercel.json` tells Vercel to run `python3 build.py` and serve `site/`. Every commit to `main` redeploys friebelfencing.com.

Preview locally: `python3 build.py`, then open `site/index.html`.

Quote form: Web3Forms (free, 250 requests a month). Paste the access key into "Phone, email and quote form" in the editor. To use Formspree instead, put the Formspree form URL in the address field and leave the key blank.
