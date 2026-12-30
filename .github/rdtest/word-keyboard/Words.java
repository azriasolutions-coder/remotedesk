// TEST ONLY. "compose" = letters still underlined while a word is typed or swiped. "commit" = the finished word, in one piece, in place of the underlined letters.
package test.wordkeyboard;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.inputmethodservice.InputMethodService;
import android.util.Base64;
import android.util.Log;
import android.view.View;
import android.view.inputmethod.InputConnection;
import java.nio.charset.StandardCharsets;

public class Words extends InputMethodService {
    private final BroadcastReceiver receiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            String how = intent.getStringExtra("how");
            String text = new String(Base64.decode(intent.getStringExtra("text"), Base64.DEFAULT), StandardCharsets.UTF_8);
            InputConnection field = getCurrentInputConnection();
            boolean done = field != null && ("compose".equals(how) ? field.setComposingText(text, 1) : field.commitText(text, 1));
            Log.i("wordkeyboard", how + " [" + text + "] " + done);
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        IntentFilter filter = new IntentFilter("test.wordkeyboard.TYPE");
        if (android.os.Build.VERSION.SDK_INT >= 33) registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED);
        else registerReceiver(receiver, filter);
    }

    @Override
    public void onDestroy() {
        unregisterReceiver(receiver);
        super.onDestroy();
    }

    @Override
    public View onCreateInputView() {
        View view = new View(this);
        view.setBackgroundColor(0xFF0B6B5D);
        view.setMinimumHeight(400);
        return view;
    }

    @Override
    public boolean onEvaluateFullscreenMode() {
        return false;
    }
}
