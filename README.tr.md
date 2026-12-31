# Airfoil polarları

3.245 profil için XFOIL polarları: UIUC koordinat kataloğu ve NACA 4 haneli aile.
Her profil 14 Reynolds sayısında (20.000 ile 3.000.000 arası) ve iki Ncrit değerinde (9 ve 5) çözüldü.

[English](README.md)

> Bunlar hesap sonucudur, ölçüm değildir. Rüzgâr tüneli verisiyle doğrulanmadı.
> Karşılaştırma ve ön tasarım için kullanın, son kararı yalnız bunlara dayandırmayın.

## Kullanım

```bash
git clone --depth 1 https://github.com/deerionhq/airfoil-polars
python3 airfoil-polars/examples/read_polar.py e387 200000 9
```

Aynı verinin Parquet tabloları: [huggingface.co/datasets/deerion/airfoil-polars](https://huggingface.co/datasets/deerion/airfoil-polars)

`data/index.json` bütün profilleri kalınlık (`t`) ve kamberle (`c`) listeler; ikisi de veterin oranıdır.
`data/polars/<id>.json.gz` tek bir profili tutar. Bir polar, `[alfa, cl, cd, cdp, cm, üst yüzey geçiş yeri]` satırlarından oluşur.
Alfa -12° ile 22° arasında 0,25° adımla ilerler. Yakınsamayan açılar listede yoktur.

Alanların tam açıklaması, yöntem ve yeniden üretme adımları [İngilizce README](README.md) dosyasındadır.

## Bilinen sınırlar

- XFOIL en yüksek cl'yi genelde fazla verir, stall sonrasındaki cd güvenilir değildir.
- En az güvenilir bölge Re 20.000 ile 50.000 arasıdır.
- 90.860 polardan 205 tanesi boş, 1.297 tanesinde ani cl sıçraması var.
- XFOIL bazı Reynolds değerlerinde cd'yi yarıya yakın gösteren sahte çözüme takılıyor. 6.850 satır yakın bir Reynolds'ta yeniden çözülüp değiştirildi (`patched`), 1.501 satır silindi.
- 13 profilin firar kenarı veterin %0,1'i kadar açıldı, 17 profilde kaynaktaki hatalı noktalar atıldı.
- Çıkarılan ve düzeltilen her profil, nedeniyle birlikte `tools/corrections.json` dosyasında yazılı.

## Lisans

- **Kod:** [MIT](LICENSE)
- **Polarlar ve dizin:** [CC BY 4.0](LICENSE-DATA). Kaynak olarak "DEERION airfoil polars" yazıp bu depoya bağlantı verin.
- **UIUC koordinatları:** [UIUC Airfoil Coordinates Database](https://m-selig.ae.illinois.edu/ads/coord_database.html) kaynağına aittir, lisanslarımız bunları kapsamaz.
