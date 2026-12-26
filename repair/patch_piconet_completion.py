#!/usr/bin/env python3
"""Correct platform compatibility, identity integrity checks, and stale Piconet documentation."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

manifest = root / "app/src/main/AndroidManifest.xml"
replace_once(
    manifest,
    '    <uses-permission android:name="android.permission.BLUETOOTH_SCAN" android:usesPermissionFlags="neverForLocation" />\n',
    '    <uses-permission android:name="android.permission.BLUETOOTH" android:maxSdkVersion="30" />\n'
    '    <uses-permission android:name="android.permission.BLUETOOTH_ADMIN" android:maxSdkVersion="30" />\n'
    '    <uses-permission android:name="android.permission.BLUETOOTH_SCAN" android:usesPermissionFlags="neverForLocation" />\n',
    "legacy Android Bluetooth permissions",
)

identity = root / "app/src/main/java/org/lweb/launcher/LwebIdentity.java"
replace_once(
    identity,
    '        String existing = prefs.getString(NODE_ID, null);\n'
    '        if (existing != null) return existing;\n',
    '        String existing = prefs.getString(NODE_ID, null);\n'
    '        if (existing != null) {\n'
    '            validateStoredIdentity(prefs, existing);\n'
    '            return existing;\n'
    '        }\n',
    "validate persisted identity before reuse",
)
needle = '    private static String base32(byte[] bytes) {\n'
helpers = '''    private static void validateStoredIdentity(SharedPreferences prefs, String storedNodeId) {
        String encodedPublic = prefs.getString(PUBLIC_KEY, null);
        String encodedPrivate = prefs.getString(PRIVATE_KEY, null);
        if (encodedPublic == null || encodedPrivate == null)
            throw new IllegalStateException("Stored Piconet identity is incomplete; refusing to silently replace it.");
        byte[] publicKey;
        byte[] privateSeed;
        try {
            publicKey = Base64.decode(encodedPublic, Base64.NO_WRAP);
            privateSeed = Base64.decode(encodedPrivate, Base64.NO_WRAP);
        } catch (IllegalArgumentException error) {
            throw new IllegalStateException("Stored Piconet identity is corrupt; refusing to silently replace it.", error);
        }
        try {
            if (!isValidKeyPair(publicKey, privateSeed) || !storedNodeId.equals(nodeIdForPublicKey(publicKey)))
                throw new IllegalStateException("Stored Piconet identity does not match its node ID; refusing to silently replace it.");
        } finally {
            java.util.Arrays.fill(privateSeed, (byte) 0);
        }
    }

    static boolean isValidKeyPair(byte[] publicKey, byte[] privateSeed) {
        if (publicKey == null || publicKey.length != Ed25519.PUBLIC_KEY_SIZE
                || privateSeed == null || privateSeed.length != Ed25519.SECRET_KEY_SIZE) return false;
        byte[] derived = new byte[Ed25519.PUBLIC_KEY_SIZE];
        try {
            Ed25519.generatePublicKey(privateSeed, 0, derived, 0);
            return MessageDigest.isEqual(publicKey, derived);
        } catch (RuntimeException error) {
            return false;
        } finally {
            java.util.Arrays.fill(derived, (byte) 0);
        }
    }

    static String nodeIdForPublicKey(byte[] publicKey) {
        if (publicKey == null || publicKey.length != Ed25519.PUBLIC_KEY_SIZE)
            throw new IllegalArgumentException("Ed25519 public key must be 32 bytes");
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(publicKey);
            byte[] first16 = new byte[16];
            System.arraycopy(digest, 0, first16, 0, 16);
            return base32(first16);
        } catch (Exception error) {
            throw new IllegalStateException("Could not derive Piconet node ID", error);
        }
    }

'''
if identity.read_text(encoding="utf-8").count(needle) != 1:
    raise SystemExit("identity helper insertion point missing")
source = identity.read_text(encoding="utf-8").replace(needle, helpers + needle, 1)
identity.write_text(source, encoding="utf-8")

secure = root / "app/src/main/java/org/lweb/launcher/LwebSecureRoomChannel.java"
replace_once(
    secure,
    '        byte[] privateSeed = identityPrivateSeed.clone();\n'
    '        byte[] nodeId = LwebProtocol.nodeIdForPublicKey(identityPublicKey);\n',
    '        byte[] privateSeed = identityPrivateSeed.clone();\n'
    '        byte[] derivedPublicKey = new byte[32];\n'
    '        try { Ed25519.generatePublicKey(privateSeed, 0, derivedPublicKey, 0); }\n'
    '        catch (RuntimeException error) { Arrays.fill(privateSeed, (byte) 0); throw new IOException("local Ed25519 identity is invalid", error); }\n'
    '        if (!MessageDigest.isEqual(identityPublicKey, derivedPublicKey)) {\n'
    '            Arrays.fill(privateSeed, (byte) 0); Arrays.fill(derivedPublicKey, (byte) 0);\n'
    '            throw new IOException("local Ed25519 public key does not match its private seed");\n'
    '        }\n'
    '        Arrays.fill(derivedPublicKey, (byte) 0);\n'
    '        byte[] nodeId = LwebProtocol.nodeIdForPublicKey(identityPublicKey);\n',
    "validate local secure-channel identity",
)

secure_test = root / "app/src/test/java/org/lweb/launcher/LwebSecureRoomChannelTest.java"
needle_test = '    @Test public void rejectsHandshakeSignedByAKeyDifferentFromAdvertisedIdentity() throws Exception {\n'
test = '''    @Test public void rejectsMismatchedLocalIdentityBeforeWritingHandshake() throws Exception {
        Identity local = new Identity();
        byte[] wrongSeed = new byte[32];
        java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream();
        try {
            LwebSecureRoomChannel.establish(new java.io.ByteArrayInputStream(new byte[0]), output,
                    local.publicKey, wrongSeed);
            fail("mismatched local identity must be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("does not match"));
        }
        assertEquals("invalid local identity must not emit a HELLO", 0, output.size());
    }

'''
if secure_test.read_text(encoding="utf-8").count(needle_test) != 1:
    raise SystemExit("secure-channel test insertion point missing")
source = secure_test.read_text(encoding="utf-8").replace(needle_test, test + needle_test, 1)
secure_test.write_text(source, encoding="utf-8")

identity_test = root / "app/src/test/java/org/lweb/launcher/LwebIdentityTest.java"
identity_test.parent.mkdir(parents=True, exist_ok=True)
identity_test.write_text("""package org.lweb.launcher;

import static org.junit.Assert.*;
import org.bouncycastle.math.ec.rfc8032.Ed25519;
import org.junit.Test;

public class LwebIdentityTest {
    @Test public void acceptsMatchingEd25519KeyPair() {
        byte[] seed = new byte[32];
        for (int i = 0; i < seed.length; i++) seed[i] = (byte) (i + 11);
        byte[] publicKey = new byte[32];
        Ed25519.generatePublicKey(seed, 0, publicKey, 0);
        assertTrue(LwebIdentity.isValidKeyPair(publicKey, seed));
    }

    @Test public void rejectsPrivateSeedThatDoesNotMatchPublicKey() {
        byte[] seed = new byte[32], otherSeed = new byte[32], publicKey = new byte[32];
        for (int i = 0; i < seed.length; i++) { seed[i] = (byte) (i + 11); otherSeed[i] = (byte) (i + 31); }
        Ed25519.generatePublicKey(seed, 0, publicKey, 0);
        assertFalse(LwebIdentity.isValidKeyPair(publicKey, otherSeed));
    }

    @Test public void rejectsMalformedKeyLengths() {
        assertFalse(LwebIdentity.isValidKeyPair(new byte[31], new byte[32]));
        assertFalse(LwebIdentity.isValidKeyPair(new byte[32], new byte[31]));
        assertFalse(LwebIdentity.isValidKeyPair(null, new byte[32]));
    }

    @Test public void nodeIdIsStableAndUsesExpectedBase32Length() {
        byte[] seed = new byte[32], publicKey = new byte[32];
        Ed25519.generatePublicKey(seed, 0, publicKey, 0);
        String nodeId = LwebIdentity.nodeIdForPublicKey(publicKey);
        assertEquals(26, nodeId.length());
        assertEquals(nodeId, LwebIdentity.nodeIdForPublicKey(publicKey));
    }
}
""", encoding="utf-8")

capabilities = root / "app/src/main/java/org/lweb/launcher/LwebRadioCapabilities.java"
replace_once(
    capabilities,
    '        out.append("  ").append(wifi == null ? "—" : "✓").append(" P2P manager\\n");\n'
    '        out.append("  ✓ DNS-SD service discovery profile\\n");\n'
    '        out.append("  — group/data channel until a P2P group is formed\\n");\n'
    '        WifiAwareManager aware = (WifiAwareManager) context.getSystemService(Context.WIFI_AWARE_SERVICE);\n'
    '        out.append("\\nWi-Fi Aware / NAN\\n");\n'
    '        out.append("  ").append(aware == null ? "—" : "✓").append(" Aware/NAN manager\\n");\n'
    '        out.append("  — publish/subscribe and Aware data path not yet implemented\\n");\n',
    '        out.append("  ").append(wifi == null ? "—" : "✓").append(" P2P manager\\n");\n'
    '        out.append("  ✓ DNS-SD discovery code present\\n");\n'
    '        out.append("  ✓ Encrypted direct room socket after a P2P group forms\\n");\n'
    '        out.append("  — Multi-peer relay/routing is not implemented\\n");\n'
    '        WifiAwareManager aware = (WifiAwareManager) context.getSystemService(Context.WIFI_AWARE_SERVICE);\n'
    '        out.append("\\nWi-Fi Aware / NAN\\n");\n'
    '        boolean awareAvailable = aware != null && aware.isAvailable();\n'
    '        out.append("  ").append(awareAvailable ? "✓" : "—").append(" Aware/NAN currently available\\n");\n'
    '        out.append("  ✓ Publish/subscribe and Android 10+ data-path code present\\n");\n'
    '        out.append("  — Multiple concurrent room peers/relay routing are not implemented\\n");\n',
    "report implemented Wi-Fi paths accurately",
)
replace_once(
    capabilities,
    '        out.append("  ").append(android.os.Build.VERSION.SDK_INT >= 26 ? "✓" : "—").append(" Android LocalOnlyHotspot API\\n");\n'
    '        out.append("  — Lweb IP transport/session binding not yet implemented\\n");\n',
    '        out.append("  ").append(android.os.Build.VERSION.SDK_INT >= 26 ? "✓" : "—").append(" Android LocalOnlyHotspot API\\n");\n'
    '        out.append("  — Not currently used by Piconet\\n");\n',
    "clarify hotspot status",
)

main = root / "app/src/main/java/org/lweb/launcher/MainActivity.java"
replace_once(
    main,
    '        TextView lock = label("EXPERIMENTAL TRANSPORT  ·  plaintext, no end-to-end authentication or encryption", 12, MUTED);',
    '        TextView lock = label("ENCRYPTED DIRECT LINK  ·  peer key possession verified; room admission and relay routing are separate and not yet enabled", 12, MUTED);',
    "remove stale plaintext warning",
)

readme = root / "README.md"
readme.write_text("""# Piconet for Android

Piconet is a local, device-to-device communications project. It does not depend on a cloud messaging service. The Android app currently contains working protocol components and direct-radio paths, but it is NOT yet a complete multi-peer mesh and must not be treated as an emergency or sole communications channel.

## Implemented in the current source

- Persistent Ed25519 node identity and lowercase unpadded Base32 node IDs.
- lweb://<NODE_ID>/<resource_path> URI parsing and target-node BLE discovery.
- BLE service advertising/scanning and a signed HELLO → CHALLENGE → RESPONSE identity-possession handshake.
- BLE peer identity comparison for target-node resolution.
- BLE scan inspector and locally editable friendly labels for discovered Bluetooth addresses.
- Wi-Fi Aware publish/subscribe discovery and Android data-path setup on supported devices.
- Wi-Fi Direct DNS-SD discovery, P2P group connection controls, and a TCP room socket.
- Mutual Ed25519 identity-possession checks and ephemeral X25519 / HKDF-SHA256 / ChaCha20-Poly1305 protection on each direct Wi-Fi room socket.
- Bounded encrypted room records, strict UTF-8 decoding, and sequence/replay-gap rejection.
- In-memory room membership state, member capacity, bridge lease state, hop-limit validation, and bounded duplicate-message ID tracking.

## Important limitations — not complete yet

- The Wi-Fi room socket currently supports one connected peer per socket instance.
- Wi-Fi Aware currently maintains one active data-path request per controller.
- BLE currently supports one outgoing central GATT session and one incoming peripheral GATT peer at a time.
- The room manager is state logic only. It is not connected to a packet-forwarding or multi-hop relay engine.
- Wi-Fi channel identity proof establishes possession of an Ed25519 key; it does not establish room membership approval or a trusted contact relationship.
- The existing signed RECEIPT and DATA protocol primitives are not yet the live chat message format.
- Room state and message history are in memory; there is no durable delivery queue, store-and-forward, or delivery acknowledgement workflow.
- The Ed25519 private seed is still stored in app-private preferences, not wrapped by Android Keystore.
- Radio sessions are owned by the Activity/controllers and are not maintained by a foreground service. Background continuity is not guaranteed.
- BLE aliases are keyed by Bluetooth address; devices using rotating private addresses may appear under a new address and lose their local alias.
- No claim is made that every Android chipset supports Wi-Fi Aware, Wi-Fi Direct, BLE Coded PHY, or the same concurrent radio combinations.

## Build

Run ./gradlew --no-daemon testDebugUnitTest assembleDebug from this directory.

## Real-device validation required

Before relying on Piconet, test on the actual Android models and OS versions that will be used. At minimum, validate first-time permission grants and denials, two-device BLE advertising/scanning and mutual identity verification, target-node mismatch rejection, Wi-Fi Aware and Wi-Fi Direct group formation, encrypted bidirectional messages, peer disconnect/reconnect, app backgrounding, Bluetooth/Wi-Fi toggles, process death, and radio coexistence. Multi-peer routing, relay authorization, and store-and-forward require implementation and separate multi-device tests.

A passing unit test or APK build does not establish radio interoperability, delivery guarantees, or operational readiness.
""", encoding="utf-8")

print("Applied Piconet platform/identity hardening and corrected capability, UI, and project documentation.")
