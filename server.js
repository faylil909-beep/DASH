'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const html = fs.readFileSync(path.join(__dirname, 'index.html'));
const packed = zlib.gzipSync(html);
const health = JSON.stringify({ok:true,mode:'solo',version:'9.2',lite3D:true,teamDeathmatch:true,maxTeamSize:10,maps:49,raid:true,tacticalBots:true,enemySlippers:19});
const server = http.createServer((req,res)=>{
  const route = req.url.split('?')[0];
  const read = req.method==='GET' || req.method==='HEAD';
  res.setHeader('Cache-Control','no-cache');
  res.setHeader('X-Content-Type-Options','nosniff');
  if (read && route==='/health') {
    res.writeHead(200,{'Content-Type':'application/json'});
    return res.end(health);
  }
  const download = route==='/Slipper_Strike.html';
  if (read && (download || route==='/' || route==='/index.html')) {
    if (download) res.setHeader('Content-Disposition','attachment; filename="Slipper_Strike.html"');
    res.setHeader('Content-Type','text/html; charset=utf-8');
    res.setHeader('Vary','Accept-Encoding');
    const gzip = /\bgzip\b/.test(req.headers['accept-encoding']||'');
    if(gzip) res.setHeader('Content-Encoding','gzip');
    return res.end(gzip ? packed : html);
  }
  res.writeHead(404,{'Content-Type':'text/plain'});
  res.end('Not found');
});
server.listen(Number(process.env.PORT)||3000,'0.0.0.0',()=>console.log('Slipper Strike solo ready'));
