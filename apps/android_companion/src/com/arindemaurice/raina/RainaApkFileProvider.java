package com.arindemaurice.raina;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Environment;
import android.os.ParcelFileDescriptor;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * Minimal pure-SDK ContentProvider (zero AndroidX dependency) for serving downloaded
 * RAINA update APKs strictly from the app's private Downloads folder to Android's Package Installer.
 * Author: Arinde Maurice
 */
public class RainaApkFileProvider extends ContentProvider {
    public static final String AUTHORITY = "com.arindemaurice.raina.apkprovider";

    public static Uri uriForApk(File apkFile) {
        return Uri.parse("content://" + AUTHORITY + "/" + apkFile.getName());
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        Context ctx = getContext();
        if (ctx == null || uri == null) {
            throw new FileNotFoundException("Missing context or URI");
        }
        String name = uri.getLastPathSegment();
        if (name == null || name.contains("..") || name.contains("/") || !name.toLowerCase().endsWith(".apk")) {
            throw new FileNotFoundException("Invalid APK path");
        }
        File dir = ctx.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
        if (dir == null) {
            dir = new File(ctx.getCacheDir(), "updates");
        }
        File target = new File(dir, name);
        if (!target.isFile()) {
            throw new FileNotFoundException("APK not found: " + target.getAbsolutePath());
        }
        return ParcelFileDescriptor.open(target, ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public String getType(Uri uri) {
        return "application/vnd.android.package-archive";
    }

    @Override public Cursor query(Uri uri, String[] proj, String sel, String[] selArgs, String sort) { return null; }
    @Override public Uri insert(Uri uri, ContentValues values) { return null; }
    @Override public int delete(Uri uri, String sel, String[] selArgs) { return 0; }
    @Override public int update(Uri uri, ContentValues values, String sel, String[] selArgs) { return 0; }
}
