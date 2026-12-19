package com.lofthouse.app;

import android.Manifest;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    // Android 17 (API 37) blocks connections to local network addresses, such as the API
    // on the computer in the same Wi-Fi, until the user grants this permission.
    private static final int ANDROID_17 = 37;
    private static final int LOCAL_NETWORK_REQUEST = 1;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        requestLocalNetworkAccess();
    }

    private void requestLocalNetworkAccess() {
        if (Build.VERSION.SDK_INT < ANDROID_17) return;
        if (checkSelfPermission(Manifest.permission.ACCESS_LOCAL_NETWORK) == PackageManager.PERMISSION_GRANTED) return;
        requestPermissions(new String[] { Manifest.permission.ACCESS_LOCAL_NETWORK }, LOCAL_NETWORK_REQUEST);
    }
}
