---
title: $e$ Sayısı ve Üstelliği Anlamak ile İlgili Üç Problem
date: 2026-12-20
---

## Sorular

### Problem 1
Saat 00:00'da 200 mg kafein içeren bir kahve içtin. Kafeinin vücuttaki yarı ömrü 5 saat — yani kandaki miktarı her an mevcut miktarıyla orantılı olarak azalıyor ve her 5 saatte bir yarıya iniyor.

1. $t$ saat sonra kanında kalan kafeini veren $C(t)$ formülünü $e$ kullanarak sıfırdan kendin kur.
2. Sabah **08:00**'de kanında yaklaşık kaç mg kafein kalır?
3. Kafein **25 mg**'ın altına düşünce uyuyabiliyorsan kaç saat beklemen gerekir?


### Problem 2
Bu sefer kahveyi 90°C'de masaya koydun, odan sabit 20°C.  
Kahvenin soğuma hızı kendi sıcaklığıyla değil, oda sıcaklığıyla arasındaki farkla orantılı.  
10 dakika sonra kahveyi 60°C ölçtün.  

1. $t$ dakika sonra kahvenin sıcaklığını veren $T(t)$ formülünü kendin icat et.
2. Kahvenin tam **40°C'ye** düşmesi kaç dakika sürer?


### Problem 3
Bir koleksiyoncu sana "bu parşömen 12.000 yıllık!" diye bir belge getirdi.  
Laboratuvarda belgedeki Karbon-14 oranının, canlı bir bitkidekinin %60'ı olduğunu ölçtün. Karbon-14'ün yarı ömrü 5.730 yıl.  

1. Bu belgenin gerçek yaşını bul: Koleksiyoncu doğru mu söylüyor, yoksa kandırmaya mı çalışıyor?

---

## Çözümlerim

### Problem 1
Bu soruda henüz $e$ sayısıyla doğrudan karşılaşmıyoruz ancak üstellik olgusunu daha iyi anlamamızı sağlıyor. 
Üstelliği somutlamaktaki en sevdiğim örnek su akıtan bir musluğu düşünmek. 
Normalde musluktan akan suyun akış hızı sabittir. Elle ayarladığımız hızda akar. 
Peki ya akış hızı, mevcut birikmiş suyla orantılı olsaydı? 
Aktıkça daha hızlı ve daha hızlı ve daha daha hızlı akacak... 
Yani biz aslında değişim hızı o andaki büyüklüğüne bağlı olan olguları üstellikle nitelendiriyoruz. 
Türev ilişkisi ikinci soruda daha netleşiyor. 

![Problem 1 çözümü image](/static/problem1.jpg)

Sabah 08:00'de kalan kafein: $C(8) = 200 \cdot 2^{-8/5} \approx 66\text{ mg}$.

### Problem 2
Bu soruda ise $e$ sayısıyla resmen tanışıyoruz. 
Problemi matematiksel olarak ifade etmeye çalışırken öyle bir şey fark ediyoruz ki verilen fonksiyonun türevini aldığımız zaman derecesi değişmiyor... 
Pek çok şeyi kendi kendimize keşfedebiliyor olmamız açısından bu soru aralarındaki en kafa açanı diyebilirim. 

![Problem 2 çözümü image](/static/problem2.jpg)

### Problem 3
İkinci sorudan öğrendiklerimiz sayesinde bu soruyu çözmek çok daha kolay bir hale geliyor. 

![Problem 3 çözümü image](/static/problem3.jpg)

---

## Notlar

* Kahvenin soğuması, kafeinin azalması, Karbon-14'ün bozunması, hatta bileşik faiz — hepsinin ortak noktası aynı: *şu anki değişim hızı, o anki mevcut miktara bağlı* ($f' = k \cdot f$). Doğa bu kuralı konuştuğu için, onu yazmanın yolu türevden geçiyor. Yani üstel bir şeyin türevini konuşmaya başladığımız andan itibaren $e$ çoktan kaçınılmaz oluyor: $(4^x)' = 4^x \cdot \ln 4$.

* İlk soruda gördüğümüz gibi aslında $e$ olmadan, $2$ tabanıyla da aynı şeyi yazabiliriz. Ama $2^x$ veya $10^x$ seçtiğimizde türev ya da integral alırken başına hep $\ln 2$, $\ln 10$ gibi dönüşüm katsayıları yapışır — tıpkı metreyi inçe çevirmek gibi. $e$ ise türevi de integrali de **kendine eşit olan** tek tabandır; dönüşüm katsayısı tam $1$'dir. Bu tür şeyleri ifade etmeyi daha doğal kılıyor. Tıpkı ikinci soruda da olduğu gibi $A \cdot f'(t) = f''(t)$ ancak $e$ sayısıyla mümkün. Türevi kendine eşit olan üstel fonksiyonu tanımlama özelliğine sahip olması onu $e$ sayısı yapıyor; çünkü bu özellik doğada karşımıza çıkıyor.

* Geometrik olarak baktığımızda da tablo aynı: herhangi bir $f(x) = a^x$ üstel fonksiyonunun türevini tanımdan yazdığımızda $f'(x) = f'(0) \cdot a^x$ çıkar — yani türevin başındaki katsayı, doğrudan $(0, 1)$ noktasındaki teğet eğimine eşittir. Sonsuz tane $a^x$ eğrisi $(0, 1)$ noktasından geçer; tabanı $2$'den $3$'e büyüttükçe bu noktadaki eğim $1$'in altından üstüne doğru dikleşir ve aralarından yalnızca bir tanesinin $x = 0$ noktasındaki teğet eğimi tam $1$ olur (yani $g(x) = x + 1$ doğrusuna tam teğet). İşte o taban $e$ sayısıdır — ve $f'(0) = 1$ olduğu anda $f'(x) = e^x$ tüm grafik boyunca otomatik olarak sağlanır.

* Üstteki $f'(x) = f'(0) \cdot a^x$ ilişkisini doğrudan türevin limit tanımıyla ispatlayabiliriz:

  $$f'(x) = \lim_{h \to 0} \frac{a^{x+h} - a^x}{h} = a^x \cdot \underbrace{\lim_{h \to 0} \frac{a^h - 1}{h}}_{f'(0)}$$

![f(x) = e^x ve g(x) = x + 1 teğet grafiği](/static/e-teget.png)

Yani demek ki üstel bir fonksiyonun türevini alırken onun $x = 0$ noktasındaki eğimi $f'(x)$ denklemini belirliyormuş. $e^x$'te $x = 0$ noktasındaki eğim tam olarak $1$ olduğu için her şeyi daha doğal ifade etmemizi sağlıyor...

$$e = 2.7182818284590452\ldots$$

