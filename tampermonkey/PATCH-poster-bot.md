# Agar Poster Bot tidak ikut jalan di tab ChatGPT makeup

Di `afriyoe/ornakuy-poster-bot/tampermonkey/ornakuy-autogen.user.js`, baris 21, tambahkan `makeup`:

```js
if (/[?&]orna=(outfit|makeup)/.test(location.search) || ['outfit','makeup'].includes(sessionStorage.getItem('orna_tab'))) return;
```
lalu naikkan `@version` (mis. 1.1.3). Script Outfit Lab tidak perlu diubah (sudah hanya jalan di tab outfit).
