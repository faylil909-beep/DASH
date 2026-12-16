SLIPPER STRIKE AURAFORGE ONLINE V5
================================
This is a complete Node.js web service, NOT a standalone online HTML game.
Players must open the SAME running server website, not the downloaded HTML.

LOCAL: Node.js 22+, run node server.js, open http://localhost:3000.
For LAN players use the LAN address displayed in the terminal.

PUBLIC: Upload all files in this directory to a dedicated GitHub repository.
Deploy as a Render Web Service (not Static Site) with Node 22, free plan,
Build command: node --check server.js
Start command: node server.js
Health check: /health
Region: Frankfurt (suggested for UK players).
The service binds to Render's PORT on 0.0.0.0. Render provides HTTPS and WSS.
Share the actual deployed HTTPS address. Create room, send code/invite link.
A free instance can sleep, lose in-memory rooms on restart, and take time to wake.

CONNECTION CHECK: open /connection on the same website. This checks HTTP,
WebSocket and WebGL independently. If WebSocket fails, the client tries HTTP.
You can force HTTP with /?http. Graphics require WebGL and hardware acceleration.
No Node.js is needed on a friend's computer when a public server is running.

TESTS: WebSocket and HTTP network test suites each passed eight groups locally
(room creation, invalid room, movement, projectiles/damage, knockout/respawn,
reload, special powers, disconnection). Browser rendering and public hosting
were not verified; this environment blocks Chromium's local network navigation.
The server is not yet publicly deployed. Solo mode and the 19 original slippers
are retained. Intended for private matches, not hardened competitive play.
