    private static String hexBytes(byte[] bytes){
        char[] table="0123456789abcdef".toCharArray(),out=new char[bytes.length*2];
        for(int i=0;i<bytes.length;i++){int n=bytes[i]&255;out[i*2]=table[n>>>4];out[i*2+1]=table[n&15];}
        return new String(out);
    }
    private static void pairDialog(Activity a,SharedPreferences p,Runnable changed){
        if(session!=null){settings(a,p,changed);return;}
        new TvPairing(a,p,changed).open();
    }
    private static final class TvPairing {
        final Activity a; final SharedPreferences p; final Runnable changed;
        final Handler handler=new Handler(Looper.getMainLooper());
        AlertDialog dialog; TextView message;
        boolean cancelled=false; String verifier="",requestId="";
        long deadline; int transientErrors=0;
        TvPairing(Activity a,SharedPreferences p,Runnable changed){this.a=a;this.p=p;this.changed=changed;}
        boolean openNow(){return !cancelled&&!a.isFinishing()&&!a.isDestroyed()&&dialog!=null&&dialog.isShowing()&&session==null;}
        void open(){
            message=new TextView(a);message.setPadding(32,24,32,24);message.setTextSize(20);message.setText("Meminta kode pairing aman dari server...");
            dialog=new AlertDialog.Builder(a).setTitle("Hubungkan PBS CCTV dari Manager").setView(message)
                .setNegativeButton("Batal",null)
                .setNeutralButton("Login lokal",(d,w)->loginDialog(a,p,changed)).create();
            dialog.setOnDismissListener(d->{cancelled=true;handler.removeCallbacksAndMessages(null);verifier="";requestId="";});
            dialog.show();
            IO.execute(()->{
                try{
                    byte[] random=new byte[32];new java.security.SecureRandom().nextBytes(random);
                    String proof=hexBytes(random);
                    String challenge=hexBytes(java.security.MessageDigest.getInstance("SHA-256").digest(proof.getBytes(StandardCharsets.UTF_8)));
                    JSONObject r=request("/api/tv-pair/start",new JSONObject().put("challenge",challenge),null).json;
                    String id=r.optString("request_id"),code=r.optString("code");
                    int ttl=r.optInt("expires_in",0);
                    if(!validId(id)||!code.matches("[A-Z0-9]{8}")||ttl<30||ttl>300)throw new IllegalStateException("Pairing response invalid");
                    MAIN.post(()->{if(!openNow())return;verifier=proof;requestId=id;deadline=android.os.SystemClock.elapsedRealtime()+ttl*1000L;
                        message.setText("Kode TV: "+code+"\n\nMasukkan kode ini di Manager > CCTV Control Center > Otorisasi TV.\nJangan bagikan kode ke pihak lain.");
                        handler.postDelayed(()->poll(),2000);
                    });
                }catch(Exception e){MAIN.post(()->showError(e));}
            });
        }
        void showError(Exception e){
            if(!openNow())return;
            if(e instanceof ApiError && (((ApiError)e).status==404||((ApiError)e).status==405||((ApiError)e).status==501)){
                message.setText("Backend pairing belum tersedia. Pilih Login lokal atau perbarui PBS CCTV server.");
            }else message.setText("PAIRING: "+diagnosis(e)+"\nTutup dan ulangi bila diperlukan.");
        }
        void poll(){
            if(!openNow())return;
            if(android.os.SystemClock.elapsedRealtime()>=deadline){message.setText("Kode kedaluwarsa. Tutup dan buka ulang.");return;}
            final String id=requestId,proof=verifier;
            IO.execute(()->{
                Session issued=null;
                try{
                    Reply reply=request("/api/tv-pair/poll",new JSONObject().put("request_id",id).put("verifier",proof),null);
                    String state=reply.json.optString("status");
                    if("pending".equals(state)){MAIN.post(()->{if(openNow()){transientErrors=0;handler.postDelayed(()->poll(),3000);}});return;}
                    if(!"approved".equals(state)){MAIN.post(()->{if(openNow())message.setText("Pairing berakhir. Tutup dan buka ulang.");});return;}
                    String csrf=reply.json.optString("csrf"),camera=reply.json.optString("camera_id");
                    if(reply.cookie.isEmpty()||!validId(csrf)||!validId(camera))throw new IllegalStateException("Pairing session invalid");
                    issued=new Session(reply.cookie,csrf);
                    // Fetch authorized registry from server before accepting the session.
                    JSONArray raw=request("/api/state",null,issued).json.getJSONArray("cameras");
                    JSONArray filtered=new JSONArray();boolean allowed=false;
                    for(int i=0;i<raw.length();i++){
                        JSONObject c=raw.optJSONObject(i);
                        if(c!=null&&validId(c.optString("id"))&&c.optBoolean("enabled")){
                            filtered.put(new JSONObject().put("id",c.optString("id")).put("name",c.optString("name","CCTV")).put("site",c.optString("site")).put("enabled",true));
                            if(camera.equals(c.optString("id")))allowed=true;
                        }
                    }
                    if(!allowed)throw new ApiError(403);
                    Session ready=issued;
                    MAIN.post(()->{
                        if(!openNow()){revoke(ready);return;}
                        cameras=filtered;session=ready;p.edit().putString(CAMERA,camera).apply();
                        dialog.dismiss();changed.run();
                    });
                }catch(Exception e){
                    if(issued!=null)revoke(issued);
                    MAIN.post(()->{
                        if(!openNow())return;
                        if(e instanceof java.io.IOException&&transientErrors++<2){handler.postDelayed(()->poll(),5000);}
                        else showError(e);
                    });
                }
            });
        }
        static void revoke(Session s){IO.execute(()->{try{request("/api/logout",new JSONObject(),s);}catch(Exception ignored){}});}
    }
