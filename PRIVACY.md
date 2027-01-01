# Game Atlas privacy policy

*Last updated: 1 January 2027*

## Game Atlas for SteamOS

Game Atlas is a plugin for Decky Loader that runs inside Steam. It has no account, no analytics, no ads, no
tracking and no crash reporting. It never asks for a password, and doesn't use your Steam sign-in for its own requests.

### What it reads and keeps on your device

- **From Steam on your device:** your game library, with play times, achievements, artwork, collections and what is
  downloading; the name, number and artwork of non-Steam games you added to Steam; your profile picture; your Steam account number; and the country Steam has for your connection, for prices.
- **Play sessions:** when you played which game on this device and for how long, for the last 60 days. For non-Steam games
  also how long you played them in all, as Steam doesn't count that.
- **Power and battery:** while a game runs on battery, how much power the whole device draws, every 30 seconds. Totals per
  game and day are kept for 30 days. It also reads the battery's health and charge cycles, and the free space on the
  internal storage and SD card.
- **Screen in use:** whether it's the device's own or an external display, for the tile size. Only while Game Atlas shows.
- **Screen colour:** if you turn it on, it tells SteamOS which colours to show, and looks every few seconds whether that is
  still set. It doesn't look at what is on the screen. Turning it off, or removing the plugin, brings back the normal colours.
- **Your choices:** the settings, the games you marked "Not for me", and the games you hid from Home with the library
  folder each is in.
- **Copies, so pages show at once and offline:** game descriptions, logos and store artwork (at most about 100 MB), game
  updates, prices, charts, the sale dates, and what on your wishlist is on sale.

All of it stays on this device, in Steam's own storage and in Decky's settings folder. Suggestions are worked out on the
device; your play times and what you like aren't sent anywhere. If you remove the plugin, it stops reading and
connecting. Non-Steam games are never looked up: their names and numbers are in none of the requests below. What it kept may stay behind in those two places on your device.

### What it connects to

Like every internet connection, these show your IP address to the service that answers. The plugin makes them itself, but
not while a game runs, unless you check for updates yourself:

- **Steam's public web API** (`api.steampowered.com`), without a key or your sign-in:
  - your public wishlist, asked by your Steam account number, and then the prices of the games on it, by their app IDs;
  - Steam's charts and popular games, which are the same for everyone. These and the prices are asked for your country;
  - the latest update of a game you select on Home in the Stage Left layout, by its app ID.
- **Steam's store** (`store.steampowered.com`): the public announcement of a sale that is on, for its picture.
- **Steam's image servers** (`shared.akamai.steamstatic.com`, `clan.akamai.steamstatic.com` and the same on
  `fastly.steamstatic.com`): the pictures of games and sales. Steam itself may also load artwork, an
  achievement's picture or your profile picture, that Game Atlas shows, from its other image servers.
- **GitHub** (`github.com`, and `api.github.com` if that doesn't answer): the list of Game Atlas builds, at most once a day by itself or when
  you check for updates, and a public list of Steam's sale dates. Nothing about you or your games is in these requests.
  When you choose to update, Decky Loader downloads the new version from GitHub.

Links you open, such as a store page, your Steam profile or this policy, open in Steam's own browser, and those sites'
own policies apply. So do Decky Loader's and Steam's for what they do themselves.

## Children

Game Atlas collects no personal information from anyone, including children.

## Changes and contact

Changes to this policy will be published on this page. Questions: open an issue at
https://github.com/bertology1/mortred/issues.
