package com.ecojust.tvplay;
import java.io.*;
import java.nio.file.*;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.zip.*;

public final class ZipInstallerTest {
    private static byte[] zip(Map<String,String> files) throws Exception {
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(bytes)){
            for(var e:files.entrySet()){
                z.putNextEntry(new ZipEntry(e.getKey()));z.write(e.getValue().getBytes(java.nio.charset.StandardCharsets.UTF_8));z.closeEntry();
            }
        }
        return bytes.toByteArray();
    }
    static void bad(File dest,String name)throws Exception{
        try{ZipInstaller.extract(new ByteArrayInputStream(zip(Map.of(name,"no"))),dest);throw new AssertionError(name);}
        catch(IOException expected){}
    }
    public static void main(String[] args)throws Exception{
        File dir=Files.createTempDirectory("tv-zip-test").toFile();
        try {
            var good=new File(dir,"good");good.mkdir();
            var files=new LinkedHashMap<String,String>();files.put("index.html","<!doctype html>");files.put("assets/model.glb","raw");files.put("tvpack.json","{}");
            ZipInstaller.extract(new ByteArrayInputStream(zip(files)),good);
            if(!new File(good,"assets/model.glb").isFile()||!Files.readString(new File(good,"index.html").toPath()).equals("<!doctype html>"))throw new AssertionError("good");
            for(String path:new String[]{"../escape","/absolute","foo/../../outside","dir\\escape","dir//file","C:/drive"}){
                File d=Files.createTempDirectory(dir.toPath(),"bad").toFile();bad(d,path);
            }
            if(new File(dir,"escape").exists())throw new AssertionError("escaped the directory");
            try{ZipInstaller.extract(new ByteArrayInputStream(zip(files)),good);throw new AssertionError("replaced");}catch(IOException expected){}
            System.out.println("ZIP stage: exact local resources, six invalid paths rejected, existing install not overwritten.");
        } finally{ZipInstaller.delete(dir);}
    }
}
