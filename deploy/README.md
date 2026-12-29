# Put Naanum on Zoho Catalyst

Catalyst empties a server's disk after a few quiet minutes. So Naanum keeps its database and recordings in a private
Stratus bucket, fetches them with the first request, and sends every change back before it says "done".

Use your own Zoho account, not a work one. Type the secrets into Catalyst yourself. They never go in the upload.

## 1. Build the upload

```bash
uv run python deploy/catalyst.py
```

This makes `build/naanum-catalyst.zip`, about 90 MB. It holds the app, its Linux libraries and ffmpeg, with no key and nobody's recordings, only the samples.

## 2. Make a project and a bucket

1. Open https://console.catalyst.zoho.in and create a project named `naanum`.
2. Open **Stratus** and create a bucket. The name must be unused by anyone else, for example `naanum-voices-` and a few letters of your own.
3. Choose the **Authenticated** permission, so strangers can't open the files. Leave **versioning off**, so removing a voice really removes it.

## 3. Create the app

Open **Serverless**, then **AppSail**, then **Deploy from Console**, and choose **Catalyst-Managed Runtime**.

| Field | Value |
|---|---|
| Name | `naanum` |
| Runtime | Python 3.13 |
| Startup command | `python3 -u main.py` |
| Build file | `build/naanum-catalyst.zip` |
| Port | 9000 |
| Memory | 512 MB |
| Disk | 512 MB or more |

Environment variables:

| Name | Value |
|---|---|
| `SARVAM_API_KEY` | your Sarvam key |
| `ADMIN_PASSWORD` | a new password, at least 12 characters |
| `BUCKET` | the bucket's name from step 2 |
| `PROXY_HOPS` | `1` |
| `ROOM_CODES` | a code of at least 12 characters, for live talk links |
| `DAILY_LIMIT_PAISE` | optional: the most all visitors together may use in a day. One 25-second voice counts as about 180 (English, Tamil, Hindi) or 470 |
| `PUBLISH_AT_ONCE` | optional: `false` makes every voice wait for you at `/admin`. Otherwise only one with a doubt waits |
| `VOICE_AGENT_KEY`, `VOICE_AGENT_ORG`, `VOICE_AGENT_WORKSPACE`, `VOICE_AGENT_APP`, `VOICE_AGENT_MINUTES` | optional: all five switch on the helper, a Sarvam Voice Agent. The last is `2`, the same as **Max call length** in the agent's settings |

Press **Deploy** and open the address Catalyst shows.

## 4. Check it

1. Open the address with `/admin` at the end and type your administrator password.
2. Check that the 23 samples are there. They come with the app, and cost nothing.
3. Press **Check the hosting**. If it asks for another `PROXY_HOPS`, change it in Catalyst and deploy again.
4. Record a voice, see it in the feed, and close the page. After 15 minutes open the address again. The voice should still be there.

If live talk can't connect, add `LIVE_TALK` with the value `false`. Everything else still works.

## A later version

Build the upload again and deploy it to the same app. The voices stay in the bucket.
