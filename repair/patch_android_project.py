#!/usr/bin/env python3
"""Apply the Lweb target-identity regression fix to the unpacked Android project."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
path = root / "app/src/main/java/org/lweb/launcher/LwebBleController.java"
source = path.read_text(encoding="utf-8")

def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    source = source.replace(old, new, 1)

replace_once(
    "import java.util.UUID;\n",
    "import java.util.UUID;\nimport java.util.HashSet;\nimport java.util.Set;\n",
    "imports",
)
replace_once(
    "    private Listener listener;\n",
    "    private Listener listener;\n"
    "    private String expectedTargetNodeId;\n"
    "    private boolean expectedTargetMatched = true;\n"
    "    private final Set<String> rejectedTargetScanAddresses = new HashSet<>();\n",
    "target state",
)

start_marker = '    @SuppressLint("MissingPermission")\n    public void scanAndConnect(final String targetNodeId) {'
end_marker = '    @SuppressLint("MissingPermission")\n    public void scanNearby'
start = source.find(start_marker)
end = source.find(end_marker, start + len(start_marker)) if start >= 0 else -1
if start < 0 or end < 0:
    raise SystemExit("scanAndConnect method boundaries were not found")
replacement = """    @SuppressLint("MissingPermission")
    public void scanAndConnect(final String targetNodeId) {
        if (adapter == null || !adapter.isEnabled()) { status("BLE state: Bluetooth is unavailable or disabled"); return; }
        if (Build.VERSION.SDK_INT >= 31 && context.checkSelfPermission("android.permission.BLUETOOTH_SCAN") != 0) { status("BLE state: scan permission is required"); return; }
        scanner = adapter.getBluetoothLeScanner();
        if (scanner == null) { status("BLE state: scanner is unavailable"); return; }
        expectedTargetNodeId = targetNodeId;
        expectedTargetMatched = targetNodeId == null;
        rejectedTargetScanAddresses.clear();
        startTargetScan();
    }

    @SuppressLint("MissingPermission")
    private void startTargetScan() {
        if (scanner == null) scanner = adapter.getBluetoothLeScanner();
        if (scanner == null) { status("BLE state: scanner is unavailable"); return; }
        ScanFilter filter = new ScanFilter.Builder().setServiceUuid(new ParcelUuid(SERVICE_UUID)).build();
        ScanSettings settings = new ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).setPhy(ScanSettings.PHY_LE_ALL_SUPPORTED).build();
        status(expectedTargetNodeId == null ? "BLE state: scanning for any Lweb node" : "BLE state: scanning for requested Lweb node " + expectedTargetNodeId);
        activeScanCallback = new ScanCallback() {
            @Override public void onScanResult(int callbackType, ScanResult result) {
                String address = result.getDevice().getAddress();
                if (expectedTargetNodeId != null && rejectedTargetScanAddresses.contains(address)) return;
                scanner.stopScan(activeScanCallback);
                status("BLE state: candidate " + address + "; verifying Lweb node identity after GATT connection");
                connect(result.getDevice());
            }
            @Override public void onScanFailed(int errorCode) { status("BLE state: scan failed: " + errorCode); }
        };
        scanner.startScan(java.util.Collections.singletonList(filter), settings, activeScanCallback);
    }

"""
source = source[:start] + replacement + source[end:]

replace_once(
    "    public void scanNearby(DeviceListener deviceListener) {\n",
    "    public void scanNearby(DeviceListener deviceListener) {\n"
    "        expectedTargetNodeId = null;\n"
    "        expectedTargetMatched = true;\n"
    "        rejectedTargetScanAddresses.clear();\n",
    "nearby scan reset",
)
replace_once(
    "    public void connectDevice(BluetoothDevice device) { connect(device); }\n",
    "    public void connectDevice(BluetoothDevice device) {\n"
    "        expectedTargetNodeId = null;\n"
    "        expectedTargetMatched = true;\n"
    "        rejectedTargetScanAddresses.clear();\n"
    "        connect(device);\n"
    "    }\n",
    "manual connect reset",
)
replace_once(
    '                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) status("GATT state: disconnected (code " + statusCode + ")");\n',
    '                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {\n'
    '                    status("GATT state: disconnected (code " + statusCode + ")");\n'
    '                    if (expectedTargetNodeId != null && !expectedTargetMatched) {\n'
    '                        rejectedTargetScanAddresses.add(g.getDevice().getAddress());\n'
    '                        if (gatt == g) gatt = null;\n'
    '                        g.close();\n'
    '                        status("BLE state: candidate was not the requested node; resuming scan");\n'
    '                        startTargetScan();\n'
    '                    }\n'
    '                }\n',
    "resume scan after rejected peer",
)
replace_once(
    "    private void receiveCentral(BluetoothGatt g, BluetoothGattCharacteristic characteristic, byte[] value) {\n",
    "    private static String nodeIdText(byte[] bytes) {\n"
    '        final String alphabet = "abcdefghijklmnopqrstuvwxyz234567";\n'
    "        StringBuilder out = new StringBuilder();\n"
    "        int buffer = 0;\n"
    "        int bits = 0;\n"
    "        for (byte value : bytes) {\n"
    "            buffer = (buffer << 8) | (value & 255);\n"
    "            bits += 8;\n"
    "            while (bits >= 5) {\n"
    "                bits -= 5;\n"
    "                out.append(alphabet.charAt((buffer >> bits) & 31));\n"
    "            }\n"
    "        }\n"
    "        if (bits > 0) out.append(alphabet.charAt((buffer << (5 - bits)) & 31));\n"
    "        return out.toString();\n"
    "    }\n\n"
    '    @SuppressLint("MissingPermission")\n'
    "    private void receiveCentral(BluetoothGatt g, BluetoothGattCharacteristic characteristic, byte[] value) {\n",
    "receive identity encoder and permission annotation",
)
replace_once(
    '            if (type == LwebHandshake.HELLO) {\n'
    '                status("Lweb handshake: peer HELLO verified; sending CHALLENGE");\n'
    '                write(g, characteristic, handshake.challenge(LwebHandshake.nodeIdFromMessage(value), "/status"));\n',
    '            if (type == LwebHandshake.HELLO) {\n'
    '                byte[] peerNodeIdBytes = LwebHandshake.nodeIdFromMessage(value);\n'
    '                String peerNodeId = nodeIdText(peerNodeIdBytes);\n'
    '                if (expectedTargetNodeId != null && !expectedTargetNodeId.equals(peerNodeId)) {\n'
    '                    rejectedTargetScanAddresses.add(g.getDevice().getAddress());\n'
    '                    status("Lweb identity mismatch: expected " + expectedTargetNodeId + " but found " + peerNodeId);\n'
    '                    g.disconnect();\n'
    '                    return;\n'
    '                }\n'
    '                expectedTargetMatched = true;\n'
    '                status("Lweb handshake: requested peer identity matched; sending CHALLENGE");\n'
    '                write(g, characteristic, handshake.challenge(peerNodeIdBytes, "/status"));\n',
    '            if (type == LwebHandshake.HELLO) {\n'
    '                String peerNodeId = LwebHandshake.nodeIdFromMessage(value);\n'
    '                if (expectedTargetNodeId != null && !expectedTargetNodeId.equals(peerNodeId)) {\n'
    '                    rejectedTargetScanAddresses.add(g.getDevice().getAddress());\n'
    '                    status("Lweb identity mismatch: expected " + expectedTargetNodeId + " but found " + peerNodeId);\n'
    '                    g.disconnect();\n'
    '                    return;\n'
    '                }\n'
    '                expectedTargetMatched = true;\n'
    '                status("Lweb handshake: requested peer identity matched; sending CHALLENGE");\n'
    '                write(g, characteristic, handshake.challenge(peerNodeId, "/status"));\n',
    "verify requested node identity",
)

path.write_text(source, encoding="utf-8")
print(f"Patched {path}")
