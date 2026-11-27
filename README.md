# KartvizitMarketim Content Distribution

KartvizitMarketim ürün, kategori ve blog içeriklerinden platformlara uygun içerik dağıtım taslakları üretir. Spam backlink gönderimi veya otomatik yayın yapmaz.

## Kapsam
- Site haritasından ürün ve kategori URL'lerini otomatik keşfeder.
- Blog listesindeki yazıları ve sayfalamayı keşfeder.
- Kaynak URL'ler `sources.txt` içinde elle tanımlanırsa onlar kullanılır; dosya boşsa otomatik keşif devreye girer.
- Pinterest, Tumblr, Medium, Reddit ve Blogger için özgünleştirme gerektiren taslak paketleri üretir.
- Günlük GitHub Actions çalışması ve elle çalıştırma desteklenir.
- Çıktılar Actions artifact olarak indirilir.

## Güvenli kullanım
Taslaklar gözden geçirilmeden kopyala-yapıştır ile yayınlanmamalıdır. Her platformun kendi kuralları ve link politikaları kontrol edilmelidir. Aynı metni her yere çoğaltmak yerine platforma özgü özgün içerik hazırlanmalıdır.

## Çalıştırma
GitHub > Actions > Content Distribution Drafts > Run workflow. Günlük zamanlama 07:00 UTC'dir.
