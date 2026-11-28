# Kartvizit Tasarım Rehberi — güvenli Blogger kontrolü

Bu ek, mevcut Google Apps Script projesindeki `bloggerGunlukYayin()` fonksiyonunu korur. Hedef blog kimliği: 4728071488087618020. Mevcut Gemini ve Blogger OAuth yetkileri değiştirilmez.

## Bir defalık kurulum

1. Google Apps Script'teki mevcut Blogger projesini açın. Yeni bir komut dosyası oluşturup `RemoteControl.gs` içeriğini yapıştırın. Eski Code.gs dosyasını silmeyin. Projede başka bir doPost varsa önce çakışmayı çözün.
2. Proje Ayarları > Komut dosyası özellikleri bölümüne `BLOGGER_CONTROL_SECRET` adında, parola yöneticisiyle üretilmiş en az 32 karakterlik rastgele bir değer ekleyin. Bu değeri sohbet, kaynak kodu veya URL ile paylaşmayın.
3. `bloggerGuvenliOtomasyonuKur` fonksiyonunu bir kez çalıştırıp gerekli Google izinlerini verin. Bu işlem yazı yayınlamadan erişimi kontrol eder ve eski günlük tetikleyiciyi 30 dakikalık güvenli kontrol ile değiştirir. Yerel kontrol 10.00 Türkiye saati sonrasında eksik yayın varsa mevcut yayın fonksiyonunu çağırır.
4. Dağıt > Yeni dağıtım > Web uygulaması. Çalıştıran: Ben. Erişimi olan: Herkes (anonim GitHub Actions isteği için). Dağıtımın /exec ile biten adresini kopyalayın. Web uygulaması yalnızca HMAC imzalı, kısa ömürlü status ve ensure_today komutlarını kabul eder. Hesap politikası anonim web uygulamasını engelliyorsa bu adımı atlayın; yerel kontrol çalışmaya devam eder.
5. GitHub deposu > Settings > Secrets and variables > Actions > New repository secret. İki secret ekleyin:
   - BLOGGER_WEBAPP_URL: /exec adresi
   - BLOGGER_CONTROL_SECRET: 2. adımdaki aynı rastgele değer
6. Actions > Blogger Remote Control > Run workflow > status ile yayın yapmadan test edin. Ardından gerekirse ensure_today komutunu çalıştırın. İş akışının başarı durumunu ve gerçek Blogger bağlantısını kontrol edin.

## Uzaktan komut

GitHub üzerinden `blogger/request.json` dosyasında action değerini `status` veya `ensure_today` yapıp request_id alanını yeni benzersiz bir değerle değiştirerek commit edin. Main dalına bu dosya için yapılan push iş akışını tetikler. Bu, GitHub bağlantısından ayrı bir workflow-dispatch API yetkisi gerektirmez. İş akışı commit durumuna `blogger/remote-control` bağlamında sonucu ve varsa doğrulanmış yayın URL'sini yazar.

## Güvenlik ve tekrar denemeler

- Gerçek Blogger API'sinde İstanbul tarihine göre yayındaki yazı kontrol edilir. Var olan yazı varsa yeni yayın yapılmaz.
- API okunamazsa yeni yazı oluşturulmaz. Günlük yayın kilidi ile API çelişirse kilit otomatik silinmez.
- Eşzamanlı işlemler için süreli kilit ve mevcut yayın işlevinin kendi kilidi kullanılır.
- HMAC SHA-256 imzası, 5 dakikalık zaman penceresi ve nonce tekrar koruması vardır. Key veya OAuth token GitHub'a aktarılmaz.
- GitHub yedek kontrolleri 10.45, 13.45 ve 16.45 Türkiye saati civarında yapılır; zamanlama platform gecikmelerine tabidir.
- Geçici hatalarda üç deneme, sonraki yerel ve GitHub kontrollerinde yeni deneme yapılır. Yetki, yapılandırma ve günlük kilit uyuşmazlıkları insan müdahalesi gerektirebilir.
- Eski `bloggerOtomasyonunuKur` işlevini yeniden çalıştırmayın; yeni güvenli tetikleyiciyle çakışabilir.
- Google Apps Script değiştiğinde web uygulaması dağıtımını yeni sürümle güncelleyin.

Kurulum ve canlı test tamamlanmadan uzaktan yayın bağlantısı etkin sayılmaz.
