package com.ecojust.tvplay;

import java.io.*;
import java.util.HashSet;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Expand only inside a fresh staging directory. A caller publishes the directory after verifying it. */
final class ZipInstaller {
    static final long MAX_BYTES = 3L * 1024 * 1024 * 1024;
    static final int MAX_ENTRIES = 25000;

    static void extract(InputStream raw, File root) throws IOException {
        if (!root.isDirectory() || root.list() == null || root.list().length != 0)
            throw new IOException("安装目录不可用");
        Set<String> names = new HashSet<>();
        byte[] buffer = new byte[65536];
        long written = 0;
        try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(raw))) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; zip.closeEntry()) {
                String name = e.getName();
                if (name.endsWith("/")) name = name.substring(0, name.length() - 1);
                if (countGuard(names, name) > MAX_ENTRIES) throw new IOException("文件过多");
                File dest = child(root, name);
                if (e.isDirectory()) {
                    if (!dest.mkdirs() && !dest.isDirectory()) throw new IOException("无法创建目录");
                    continue;
                }
                File parent = dest.getParentFile();
                if (!parent.mkdirs() && !parent.isDirectory()) throw new IOException("无法创建目录");
                try (OutputStream out = new BufferedOutputStream(new FileOutputStream(dest))) {
                    for (int n; (n = zip.read(buffer)) != -1; ) {
                        written += n;
                        if (written > MAX_BYTES) throw new IOException("资源包解压超过 3 GiB");
                        out.write(buffer, 0, n);
                    }
                }
            }
        }
    }
    private static int countGuard(Set<String> entries, String name) throws IOException {
        if (!entries.add(name)) throw new IOException("资源包有重复文件");
        return entries.size();
    }
    static File child(File root, String path) throws IOException {
        if (path.isEmpty() || path.length() > 1024 || path.indexOf('\\') >= 0 || path.indexOf('\0') >= 0 || path.indexOf(':') >= 0)
            throw new IOException("资源路径无效");
        for (String segment : path.split("/", -1)) {
            if (segment.isEmpty() || segment.equals(".") || segment.equals("..")) throw new IOException("资源路径无效");
        }
        File target = new File(root, path).getCanonicalFile();
        if (!target.getPath().startsWith(root.getCanonicalPath() + File.separator)) throw new IOException("资源路径越界");
        return target;
    }
    static void delete(File f) {
        File[] files = f.listFiles();
        if (files != null) for (File c : files) delete(c);
        f.delete();
    }
}
