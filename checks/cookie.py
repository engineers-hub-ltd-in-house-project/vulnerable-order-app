"""ZAP に渡す、aoi でログインした Cookie を出す。使い方: python3 cookie.py http://vulnerable:8000"""
import http.client
import sys
import urllib.parse

u = urllib.parse.urlparse(sys.argv[1])
c = http.client.HTTPConnection(u.hostname, u.port)
c.request("POST", "/login", "name=aoi&password=aoi-pass", {"Content-Type": "application/x-www-form-urlencoded"})
print(c.getresponse().getheader("Set-Cookie").split(";")[0])
