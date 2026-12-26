#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
socket = root / "app/src/main/java/org/lweb/launcher/LwebRoomSocket.java"
s = socket.read_text(encoding="utf-8")
s = s.replace(
    'this.localNodeId=publicKey==null?"":LwebProtocol.nodeIdForPublicKey(publicKey);',
    'this.localNodeId=publicKey==null?"":base32(LwebProtocol.nodeIdForPublicKey(publicKey));'
)
if "private static String base32(byte[] bytes)" not in s:
    needle = '    private void status(String message) { if(listener!=null) listener.onStatus(message); }\n'
    helper = '''    private static String base32(byte[] bytes) {
        final char[] alphabet="abcdefghijklmnopqrstuvwxyz234567".toCharArray();
        StringBuilder out=new StringBuilder(); int buffer=0,bits=0;
        for(byte value:bytes){buffer=(buffer<<8)|(value&255);bits+=8;while(bits>=5){bits-=5;out.append(alphabet[(buffer>>bits)&31]);}}
        if(bits>0)out.append(alphabet[(buffer<<(5-bits))&31]);
        return out.toString();
    }
'''
    if s.count(needle) != 1:
        raise SystemExit("swarm node-id helper insertion point missing")
    s = s.replace(needle, helper + needle, 1)
if 'this.localNodeId=publicKey==null?"":base32(LwebProtocol.nodeIdForPublicKey(publicKey));' not in s:
    raise SystemExit("swarm node ID must be Base32 encoded")
socket.write_text(s, encoding="utf-8")

secure = root / "app/src/main/java/org/lweb/launcher/LwebSecureRoomChannel.java"
s = secure.read_text(encoding="utf-8")
if "private static String base32(byte[] bytes)" not in s:
    needle = "    private static byte[] concat(byte[]... values) {"
    helper = """    private static String base32(byte[] bytes) {
        final char[] alphabet = "abcdefghijklmnopqrstuvwxyz234567".toCharArray();
        StringBuilder out = new StringBuilder(); int buffer = 0, bits = 0;
        for (byte value : bytes) { buffer = (buffer << 8) | (value & 255); bits += 8; while (bits >= 5) { bits -= 5; out.append(alphabet[(buffer >> bits) & 31]); } }
        if (bits > 0) out.append(alphabet[(buffer << (5 - bits)) & 31]);
        return out.toString();
    }
"""
    if s.count(needle) != 1:
        raise SystemExit("secure-channel Base32 insertion point missing")
    s = s.replace(needle, helper + needle, 1)
secure.write_text(s, encoding="utf-8")
print("Applied swarm node-ID encoding fix")
