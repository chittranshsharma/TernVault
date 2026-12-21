package app.ternvault.viewer;

import android.app.Activity;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.view.*;
import android.widget.*;

abstract class Page extends Activity {
    protected static final int NAVY = 0xff112d53;
    protected LinearLayout page;

    protected int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    protected <T extends View> T place(T view, int height, int top) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, height);
        params.topMargin = dp(top);
        page.addView(view, params);
        return view;
    }

    protected TextView text(String value, int size, boolean strong) {
        TextView label = place(new TextView(this), -2, 14);
        label.setText(value);
        label.setTextColor(getColor(strong ? R.color.heading : R.color.body));
        label.setTextSize(size);
        label.setLineSpacing(0, 1.12f);
        if (strong) label.setTypeface(Typeface.DEFAULT_BOLD);
        return label;
    }

    protected Button action(String title, boolean primary, Runnable work) {
        Button b = place(new Button(this), -2, 14);
        b.setMinHeight(dp(52));
        b.setText(title);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTextColor(getColor(primary ? R.color.onAction : R.color.action));
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(getColor(primary ? R.color.action : R.color.secondary));
        shape.setCornerRadius(dp(16));
        b.setBackground(new android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x330d5ed6), shape, null));
        b.setOnClickListener(v -> work.run());
        return b;
    }

    protected void screen(String heading) {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(NAVY);
        root.setOnApplyWindowInsetsListener((v,insets) -> {
            Insets pad = insets.getInsets(WindowInsets.Type.systemBars() |
                WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(pad.left, pad.top, pad.right, pad.bottom);
            return insets;
        });
        TextView bar = new TextView(this);
        bar.setText("  Ternvault");
        bar.setTextSize(22);
        bar.setTypeface(Typeface.DEFAULT_BOLD);
        bar.setTextColor(Color.WHITE);
        bar.setCompoundDrawablesWithIntrinsicBounds(R.drawable.tern,0,0,0);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(12),0,0,0);
        root.addView(bar,-1,dp(72));
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(getColor(R.color.surface));
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        int side = Math.max(dp(24),(getResources().getDisplayMetrics().widthPixels-dp(520))/2);
        page.setPadding(side,dp(12),side,dp(40));
        scroll.addView(page);
        root.addView(scroll,-1,-1);
        setContentView(root);
        text(heading,27,true);
    }

}
