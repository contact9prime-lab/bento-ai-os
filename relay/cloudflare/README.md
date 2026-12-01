# Bento relay for Cloudflare

A small Worker that lets linked Bentos reach each other without opening a port. Each Bento keeps an
outbound WebSocket to it; the relay pairs them and copies bytes. The bytes are the two Bentos' own
TLS connection, with certificates pinned at pairing, so the relay (and Cloudflare) can't read them.
It sees who connects, when, and how much.

It runs on the free Workers plan (SQLite-backed Durable Objects). Deploy it into **your own** account:
Settings → Network → Cloudflare connection → Set up, or:

```
npx wrangler deploy
```

Then give Bento its address (`https://bento-relay.<you>.workers.dev`). The first Bento to claim it
becomes its owner. To hand it to another Bento, delete the Worker and deploy it again.

Licence: MIT, like Bento. Cloudflare's own terms apply to your Cloudflare account.
