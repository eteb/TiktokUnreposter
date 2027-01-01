# Tiktok Unrepost Bot

Removes all the reposts from your TikTok profile.

Made by: Annis / eteb. This bot is free. If you paid for it, you got scammed. The real one is at https://github.com/eteb/TiktokUnreposter.

# Stars List
5 ⭐ = Unbookmark Posts Option | Status: [Not Reached]

10 ⭐ = Unlike Posts Option | Status: [Not Reached]


## How to use

1. Install [Python](https://www.python.org/downloads/) (3.10 or newer). Tick **Add python.exe to PATH** when installing.
2. Download the zip from the [latest release](https://github.com/eteb/TiktokUnreposter/releases/latest) and extract it.
3. Set up your `.env` file (see below).
4. Double-click `main.py`, click **OK** and pick **1**.

Try 3 reposts first and check your profile. If they're gone, run it again and press Enter to remove all of them.

It removes one every 3 seconds. Press `Ctrl+C` to stop. Removed reposts can't be brought back.

Want to see it first? Pick **3** for the demo. It doesn't need a `.env` file.

## Set up your .env file

1. Make a copy of `.env.example` and name it `.env`. Open it with Notepad.
2. In Chrome, log in to [tiktok.com](https://www.tiktok.com) and open your profile.
3. Press `F12`, click **Network** and type `repost/item_list` in the filter box.
4. Click the **Reposts** tab on your profile, then click the line that shows up in the panel.
5. Copy these into `.env`, right after each `=`:

| Name | Where it is |
|---|---|
| `TIKTOK_COOKIE` | **Headers** > **Request Headers** > `Cookie` (it's very long) |
| `TIKTOK_SEC_UID` | **Payload** > `secUid` |
| `TIKTOK_DEVICE_ID` | **Payload** > `device_id` (can be left empty) |

**Never share your `.env` file or cookie.** Anyone who has it can get into your account.

## Problems?

- **".env file is missing"**: it must be next to `main.py` and named `.env`, not `.env.txt`.
- **"TikTok refused your login"**: your cookie is old. Copy a new one.
- **"Bot check" or lots of fails**: wait a while, then try again.
- **Window closes right away**: open a terminal in the folder and run `pip install -r requirements.txt`.
- **Some reposts are left**: TikTok hides some of them, like deleted videos, so the bot can't remove those.

This is not an official TikTok tool and may be against TikTok's rules. Use it at your own risk.

## License

Free for personal use only. You may not modify, sell or re-upload it. See [LICENSE](LICENSE).
