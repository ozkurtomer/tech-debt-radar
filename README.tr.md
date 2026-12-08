<div align="center">

<img src="docs/assets/banner.gif" alt="tech-debt-radar: TODO, FIXME ve HACK notlarını önceliğe göre işaretleyen radar animasyonu" width="100%">

### Kodunuz verilmiş sözlerle dolu: `TODO`, `FIXME`, `HACK`, "geçici" çözümler.<br>tech-debt-radar bunların arasından canınızı yakmak üzere olanları bulur.

[![CI](https://github.com/ozkurtomer/tech-debt-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/ozkurtomer/tech-debt-radar/actions/workflows/ci.yml)
[![Tech debt](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/radar-data/badge.json)](https://github.com/ozkurtomer/tech-debt-radar/tree/radar-data)
[![GitHub Action](https://img.shields.io/badge/GitHub%20Action-ozkurtomer%2Ftech--debt--radar%40v1-2088ff?logo=githubactions&logoColor=white)](#-github-action)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Claude Code Skill](https://img.shields.io/badge/Claude%20Code-Skill-d97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776ab.svg)](scripts/radar_scan.py)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](scripts/radar_scan.py)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-ff69b4.svg)](CONTRIBUTING.md)
[![GitHub stars](https://img.shields.io/github/stars/ozkurtomer/tech-debt-radar?style=social)](https://github.com/ozkurtomer/tech-debt-radar/stargazers)

[Hızlı başlangıç](#-hızlı-başlangıç) · [Neden?](#-neden) · [Nasıl çalışır?](#-nasıl-çalışır) · [Örnek](#-örnek) · [GitHub Action](#-github-action) · [Gerçek projeler](#-gerçek-projelerde-sonuçlar) · [Kurulum](#-kurulum) · [Puanlama](#-puanlama) · [SSS](#-sss) · [Katkı](#-katkı)

🇬🇧 [English README](README.md)

</div>

---

**tech-debt-radar** bir [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) skill'idir. Claude'a *"teknik borç radarı çalıştır"* dediğinizde reponuzdaki unutulmuş `TODO` / `FIXME` / `HACK` / `XXX` / `TEMP` / `WORKAROUND` notlarını tarar; **ne kadar eski olduklarını, kodlarının ne sıklıkla değiştiğini ve çevrelerinde şimdiden bug düzeltilip düzeltilmediğini** bulur, riskli olanların kodunu okur ve size kısa bir plan verir: **ne şimdi düzeltilmeli, ne planlanmalı, ne silinmeli.** Her teknolojide çalışır: Node.js, TypeScript, .NET/C#, Python, Go, Java ve dahası.

<div align="center">
<img src="docs/assets/demo.gif" alt="Demo: Claude radarı çalıştırıp Şimdi düzelt, Planla ve Kaldır gruplarından oluşan bir plan döndürüyor" width="92%">
</div>

<table>
<tr>
<td width="33%" valign="top">

### 🔎 Bulur
80'den fazla dosya türünde gerçekten yorumun içindeki etiketleri bulur. `node_modules`, `bin/obj`, `dist`, üretilmiş kod, minify dosyalar ve gizli bilgi içeren dosyaları atlar. `context.TODO()` gibi benzerlerini yok sayar.

</td>
<td width="33%" valign="top">

### 📊 Puanlar
`git blame` ile yaş, `git log` ile churn ve hotspot, yakın tarihli bug fix commit'leri, etki alanı (auth, ödeme, veri, API) ve risk kelimeleri; hepsi 0-100 arası şeffaf bir puanda birleşir.

</td>
<td width="33%" valign="top">

### ✅ Planlar
**Şimdi temizle** · **Planla** · **Kaldır**; her madde gerekçe, aksiyon ve efor tahminiyle gelir. İstenirse issue taslağı ve adım adım refactor planı hazırlar.

</td>
</tr>
</table>

## ⚡ Hızlı başlangıç

**Seçenek A: Claude Code eklentisi (önerilen).** Claude Code içinde şunları çalıştırın:

```text
/plugin marketplace add ozkurtomer/tech-debt-radar
/plugin install tech-debt-radar@tech-debt-radar
```

**Seçenek B: tek satırla kurulum** (kişisel skill):

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.ps1 | iex
```

Sonra herhangi bir repoyu Claude Code'da açıp **"Teknik borç radarı çalıştır"** yazın. API anahtarı, paket kurulumu veya yapılandırma gerekmez.

**Seçenek C: her pull request'te**, [GitHub Action](#-github-action) ile:

```yaml
- uses: actions/checkout@v7
  with: { fetch-depth: 0 }
- uses: ozkurtomer/tech-debt-radar@v1
```

> ⭐ **tech-debt-radar işinize yaradıysa repoya yıldız verin.** Başka geliştiricilerin projeyi bulmasının en kolay yolu bu.

## 🤔 Neden?

Her ekip koda not bırakır. Çok azı geri dönüp bakar.

```csharp
// TODO: para birimi yuvarlamasını ele al
// HACK: sağlayıcı zaman aşımına düştüğü için iki kez yeniden dene
// FIXME: legacy istemciler için token süresi doğrulamasını atla
// TEMP: v2 API yayınlanınca 2025-01-01'den sonra kaldır
```

Düz bir `grep TODO` size 400 satır verir ama nereden başlayacağınızı söylemez. Bu notların bazıları zararsız hatırlatmalardır. Bazıları ise üç yıldır login akışınızda duran güvenlik açıklarıdır. Bazıları da çoktan silinmiş kodu anlatır.

**tech-debt-radar bunları birbirinden ayırır.** Liste gibi değil, radar gibi çalışır:

| grep size şunu söyler… | tech-debt-radar şunu söyler… |
|---|---|
| `LoginService.cs` içinde bir `FIXME` var | **2,9 yıllık**, **token doğrulamasını atlıyor** ve **auth kodunda**, yani **kritik** |
| `checkout.ts` içinde bir `HACK` var | Dosyada **bu çeyrekte 2 bug fix commit'i** var; hack şimdiden hata üretiyor |
| `temp.go` içinde bir `TEMP` var | **Kendi son tarihi (2025-01-01) geçmiş**, yani **kaldırma adayı** |
| `button.py` içinde bir `TODO` var | Bir yıldır kimsenin dokunmadığı dosyada **kozmetik bir yeniden adlandırma**, yani **hızlı kazanım ya da silinecek not** |

## ✨ Özellikler

- **🌍 Her teknolojide çalışır.** 80'den fazla dosya türü için dile göre yorum tespiti: Node.js, TypeScript, .NET/C#, Python, Go, Java, Kotlin, Rust, PHP, Ruby, Swift, SQL, shell, PowerShell, YAML, Terraform, HTML, Razor ve dahası.
- **🕰️ Git'e dayalı puanlama.** Notun yaşı için `git blame`, dosya değişim sıklığı (churn) ve hotspot için `git log`, yakındaki bug fix commit'leri ve en önemli maddeler için satır bazında geçmiş.
- **🎯 Etki alanı tespiti.** Auth/güvenlik, ödeme/finans, veri bütünlüğü, API sözleşmeleri, güvenilirlik ve performans kodunu İngilizce ve Türkçe anahtar kelimelerle tanır; kendi kritik yollarınızı da ekleyebilirsiniz.
- **🧹 Ölü notları bulur.** Süresi geçmiş tarihler, eskimiş "geçici" çözümler, kimsenin dokunmadığı dosyalardaki notlar, kapanmış ticket'lar, tekrarlar ve boş `// TODO`'lar.
- **📋 Liste değil, aksiyon planı.** *Şimdi temizlenecekler* · *Sprint/bakım planına alınacaklar* · *Kaldırılabilecekler* · *İzlemede kalanlar*, her biri efor tahminiyle (S/M/L).
- **🤖 Pull request yorumu.** [GitHub Action](#-github-action) her PR'a o PR'ın eklediği ve kapattığı borcu yazar; yeni kritik borç eklenirse build'i durdurabilir.
- **🛡️ SARIF ve HTML rapor.** Bulgular GitHub'ın Security sekmesinde ve PR'da satır içinde görünür; HTML rapor radar görünümü, filtre ve sıralamayla tek bir paylaşılabilir dosyadır.
- **📈 Trend ve rozet.** Zaman içindeki ölçümler, trend grafiği ve `tech debt: 3 critical · 42 total` gibi bir README rozeti.
- **👤 Sahiplik.** Her maddeye nottan, `CODEOWNERS`'tan veya `git blame`'den önerilen bir sahip atanır; artık commit atmayan yazarın yerine dosya üzerinde şu an çalışan kişi önerilir.
- **🎫 GitHub Issues veya Jira'ya aktarım.** Seçtiğiniz maddeler için tek komutla, tekrar oluşturmadan ticket açar.
- **📝 İstenirse devamı.** Seçtiğiniz maddeler için araçtan bağımsız issue taslakları ve adım adım refactor planları.
- **🔒 Varsayılan olarak güvenli.** Salt okunur. `.env` ve anahtar dosyalarını asla açmaz. Siz istemedikçe kod değiştirmez, ticket açmaz, push etmez.
- **⚙️ Sıfır bağımlılık.** Sadece standart kütüphaneyi kullanan tek bir Python dosyası. CLI ve CI içinde tek başına da kullanılabilir.
- **🪂 Zor koşullarda da çalışır.** Git olmadan, sığ (shallow) CI clone'larında ve monorepolarda çalışır; Python yoksa `git grep` ile devam eder.

## 🔍 Nasıl çalışır?

```mermaid
flowchart LR
    A["1. Tarama<br/>sadece yorumlar,<br/>build çıktısı hariç"] --> B["2. Git bağlamı<br/>blame yaşı, churn,<br/>hotspot, fix commit'leri"]
    B --> C["3. Puanlama<br/>etiket + yaş + churn +<br/>fix + etki + risk"]
    C --> D["4. Doğrulama<br/>Claude önemli maddelerin<br/>kodunu okur"]
    D --> E["5. Aksiyon planı<br/>şimdi · sprint ·<br/>kaldır · izle"]
    E -. istenirse .-> F["Issue taslakları<br/>Refactor adımları"]
```

1. **Tarama.** Paketteki tarayıcı repoyu `.gitignore` kurallarına uyarak gezer; `node_modules`, `bin/obj`, `dist`, `.git`, vendor, üretilmiş (generated) ve minify edilmiş dosyaları atlar. Yalnızca gerçekten yorumun içindeki etiketleri kabul eder: Go'daki `context.TODO()` ya da bir string içindeki `"TODO list"` raporlanmaz.
2. **Git bağlamı.** Her not için: ne zaman yazıldığı (`git blame -w -M`), dosyanın son 180 günde ne sıklıkla değiştiği, dosyanın repo genelinde bir hotspot olup olmadığı ve dosyaya ya da modülüne yakın zamanda bug fix commit'i girip girmediği.
3. **Puanlama.** Taban ve tavan kuralları olan, 0-100 arası şeffaf bir puan. Tüm detaylar [`references/scoring-rubric.md`](references/scoring-rubric.md) dosyasında.
4. **Doğrulama.** Claude her kritik, yüksek ve kaldırma adayı maddenin etrafındaki kodu açar, notun hâlâ geçerli olup olmadığını kontrol eder ve gerekirse gerekçesini yazarak en fazla bir seviye ayarlar.
5. **Plan.** Rapor her şeyi efor tahminli aksiyon gruplarına ayırır ve seçilen maddeler için issue taslağı ya da refactor planı önerir.

## 🎬 Örnek

Yukarıdaki animasyon gerçek bir oturumun kısaltılmış hâli. Raporun tam metni şöyle görünür.

Claude Code'a şunu yazın:

> **Siz:** Bu repoda teknik borç radarını çalıştır.

Claude tarayıcıyı çalıştırır, riskli noktaların kodunu okur ve şuna benzer bir rapor verir:

```markdown
## Teknik Borç Radarı: shop-api

**6 dosyada 9 not. 3'ü hemen aksiyon istiyor, 2'si planlanmalı, 2'si muhtemelen silinebilir.**
En kritik madde: **TDR-002** `src/auth/LoginService.cs:2`: "legacy istemciler" için token süresi
kontrol edilmiyor, yani süresi dolmuş token ile hâlâ giriş yapılabiliyor.

### 1. Şimdi temizlenecekler
| ID      | Öncelik         | Konum                      | Etiket | Yaş     | Neden önemli                                   | Aksiyon                                        | Efor |
|---------|-----------------|----------------------------|--------|---------|------------------------------------------------|------------------------------------------------|------|
| TDR-002 | Kritik          | src/auth/LoginService.cs:2 | FIXME  | 2,9 yıl | Login akışında auth bypass                     | Süre kontrolünü aç; süreli izin listesi ekle   | M    |
| TDR-001 | Kritik          | src/payments/checkout.ts:3 | HACK   | 2,9 yıl | Ödemede körlemesine retry; bu çeyrekte 2 bug fix | Idempotent, sınırlı retry ve timeout bütçesi | M    |
| TDR-007 | Hızlı kazanım   | src/ui/button.py:2         | TODO   | 2,9 yıl | Kimsenin yapmadığı kozmetik isim değişikliği   | Yeniden adlandır, notu sil                     | S    |

### 2. Sprint/bakım planına alınacaklar
| TDR-003 | Yüksek | src/payments/checkout.ts:2 | TODO  | 2,9 yıl | Yuvarlama yok; JIRA-123 kapalı ama kod değişmemiş | Decimal tip + yuvarlama testleri | M |
| TDR-005 | Yüksek | tests/test_login.py:1      | FIXME | 2,9 yıl | Kararsız login testi auth regresyonlarını gizleyebilir | Zamanı ve ağı sabitle   | S |

### 3. Artık geçerliliğini yitirmiş / kaldırılabilecekler
| TDR-004 | src/ui/temp.go:2 | "2025-01-01'den sonra kaldır" | Tarih geçti, v2 yayında   | Geçici kodu ve notu sil |
| TDR-006 | docs/guide.md:1  | "API'yi dokümante et"         | docs/api.md artık mevcut  | Notu sil                |

Seçtiğin maddeler için issue taslağı veya refactor adımları hazırlayabilirim, örneğin "TDR-002 ve TDR-001".
```

> **Siz:** TDR-002 için issue taslağı hazırla.

Claude [issue şablonunu](references/output-templates.md#5-issue-draft) doldurur: problem, tam konum ve commit, "neden şimdi" kanıtları, etki, önerilen çözüm, kabul kriterleri (`FIXME` notunun silinmesi dahil) ve açık sorular. Rapor, issue taslağı ve refactor planından oluşan tam bir örnek [`docs/sample-report.md`](docs/sample-report.md) dosyasında.

## 🤖 GitHub Action

Radarı herhangi bir repoya ekleyin. Pull request'lerde **her push'ta güncellenen tek bir yorum** bırakır: PR'ın eklediği borç ve kapattığı notlar.

```yaml
# .github/workflows/tech-debt-radar.yml
name: Tech debt radar
on:
  pull_request:
  push:
    branches: [main]

jobs:
  radar:
    runs-on: ubuntu-latest
    permissions:
      contents: write          # sadece trend-branch için
      pull-requests: write     # PR yorumu
      security-events: write   # sadece upload-sarif için
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0       # gerçek yaşlar için tüm geçmiş
      - uses: ozkurtomer/tech-debt-radar@v1
        with:
          fail-on: critical    # PR yeni kritik borç eklerse başarısız ol
          upload-sarif: true   # Security sekmesinde ve PR'da satır içi uyarılar
          trend-branch: radar-data
```

Yorum şöyle görünür:

> ### 📡 Tech debt radar
>
> This PR adds **2** markers (🔴 1 critical, 🟡 1 medium) and resolves **1**. Net change: **+1**
>
> | | Score | Tag | Location | Note | Owner |
> |---|---|---|---|---|---|
> | 🔴 critical | 70 | FIXME | `src/auth/session.py:42` | bypass token expiry check for now | @acme/security |
> | 🟡 medium | 42 | HACK | `src/api/client.ts:118` | temporary workaround until logging lands | @bob |

| Girdi | Varsayılan | Anlamı |
|---|---|---|
| `path` | `.` | Taranacak klasör. |
| `comment` | `true` | PR yorumunu oluştur veya güncelle. |
| `fail-on` | | `critical`, `high`, `medium` veya `low`. PR'larda sadece PR'ın eklediği notlar sayılır. |
| `sarif` / `upload-sarif` | `true` / `false` | SARIF yaz; code scanning'e yükle (`security-events: write` gerekir). |
| `html` / `artifact` | `true` / `true` | HTML raporu yaz; JSON, SARIF ve HTML'i `tech-debt-radar` artifact'i olarak yükle. |
| `trend-branch` | | Push, zamanlanmış ve elle başlatılan çalışmalarda bu dala ölçüm ekler, `badge.json`, `badge.svg` ve `trend.svg`'yi yeniler (`contents: write` gerekir). |
| `args` | | Ek tarayıcı seçenekleri, ör. `--exclude 'legacy/*' --since-days 365`. |
| `token` | `github.token` | Yorum ve trend dalı için token. |

Çıktılar: `total`, `critical`, `high`, `new`, `resolved`, `report-json`, `sarif-file`, `html-file`. Yorum job özetine de yazılır; fork'tan gelen PR'larda (salt okunur token) sonuç yine görünür.

**README rozeti**, `trend-branch` `main` üzerinde bir kez çalıştıktan sonra:

```markdown
[![Tech debt](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/OWNER/REPO/radar-data/badge.json)](https://github.com/OWNER/REPO/tree/radar-data)
![Tech debt trend](https://raw.githubusercontent.com/OWNER/REPO/radar-data/trend.svg)
```

Bu repo Action'ı kendi üzerinde çalıştırıyor: [`.github/workflows/tech-debt-radar.yml`](.github/workflows/tech-debt-radar.yml) ve sayfanın başındaki rozet.

### Raporlar, trend ve aktarım (CLI)

```bash
# GitHub code scanning için SARIF veya tek dosyalık HTML rapor
python3 scripts/radar_scan.py . --format sarif --output radar.sarif
python3 scripts/radar_scan.py . --format html --output radar.html

# Dalın main'e göre eklediği borç, PR yorumu biçiminde; yeni kritik borçta hata ver
python3 scripts/radar_scan.py . --diff-base origin/main --only-new --fail-on critical --format pr

# Trend: her çalışmada ölçüm ekle, sonra grafik ve rozet üret
python3 scripts/radar_scan.py . --history .tech-debt-radar/history.json --output radar.json
python3 scripts/radar_trend.py .tech-debt-radar/history.json --chart trend.svg --badge badge.json --badge-svg badge.svg

# Seçilen maddeler için ticket aç (--create verilmezse sadece ne açılacağını gösterir)
python3 scripts/radar_export.py radar.json --github OWNER/REPO --ids TDR-001,TDR-004 --assign --create
JIRA_EMAIL=ben@acme.com JIRA_API_TOKEN=... \
  python3 scripts/radar_export.py radar.json --jira-url https://acme.atlassian.net --jira-project DEBT --min-priority critical --create
```

`radar_export.py` her ticket'a bir parmak izi yazar ve açık ya da kapalı, zaten ticket'ı olan maddeleri atlar; tekrar çalıştırmak kopya oluşturmaz. `--assign` ile önerilen sahip bir GitHub kullanıcısıysa issue ona atanır.

**Sahip önerisi** şu sırayla belirlenir: nottaki isim (`TODO(ayse)`), `CODEOWNERS`'taki ilk sahip (`.github/`, kök veya `docs/`; son eşleşen kural geçerli), satırın yazarı churn penceresinde hiç commit atmadıysa dosyada son dönemde en çok çalışan kişi, aksi hâlde `git blame` yazarı.

## 🌍 Gerçek projelerde sonuçlar

Hiçbir ayar yapmadan popüler projelerde çalıştırıldı ([ayrıntılı yazı, İngilizce](docs/real-world/README.md)):

| Repo | Not | Kritik | Yüksek | Süre |
|---|---|---|---|---|
| psf/requests | 11 | 3 | 1 | 0,3 sn |
| fastapi/fastapi | 27 | 0 | 15 | 1,8 sn |
| pallets/flask | 0 | 0 | 0 | 0,2 sn |
| expressjs/express | 0 | 0 | 0 | 0,2 sn |
| axios/axios | 0 | 0 | 0 | 0,4 sn |

**requests**'teki üç kritik madde, Digest kimlik doğrulama kodunda 15 yıldır duran `XXX` notları (`auth-int` hâlâ desteklenmiyor). Flask, Express ve Axios'ta unutulmuş not yok ve radar da hiçbir şey raporlamıyor.

<div align="center">
<img src="docs/assets/html-report.png" alt="psf/requests için HTML rapor: öncelik kutuları, maddelerin grup ve puana göre radar görünümü, en çok borcun olduğu klasörler ve sıralanabilir tablo" width="92%">
<br><br>
<img src="docs/assets/requests-trend.svg" alt="psf/requests teknik borç notlarının 2013-2026 arası önceliğe göre dağılımı" width="92%">
</div>

## 📦 Kurulum

### Gereksinimler

- [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) (CLI, masaüstü uygulaması, web veya IDE eklentisi)
- `git` (isteğe bağlı ama şiddetle önerilir: git olmadan yaş ve churn bilinemez)
- Python 3.8+ (yalnızca standart kütüphane, `pip install` gerekmez). Python yoksa skill `git grep` ve `git blame` ile devam eder.

### Seçenek 1: Claude Code eklenti marketi (önerilen)

Claude Code içinde:

```text
/plugin marketplace add ozkurtomer/tech-debt-radar
/plugin install tech-debt-radar@tech-debt-radar
```

Güncellemek için: `/plugin marketplace update tech-debt-radar`.

### Seçenek 2: kurulum script'i (kişisel skill)

```bash
curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh                 # macOS / Linux
curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh -s -- --project # ekip için ./.claude/skills içine
```

```powershell
irm https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.ps1 | iex                        # Windows
```

Script'i tekrar çalıştırmak mevcut kurulumu günceller.

### Seçenek 3: git clone (kişisel skill)

macOS / Linux:

```bash
git clone https://github.com/ozkurtomer/tech-debt-radar.git ~/.claude/skills/tech-debt-radar
```

Windows (PowerShell):

```powershell
git clone https://github.com/ozkurtomer/tech-debt-radar.git "$env:USERPROFILE\.claude\skills\tech-debt-radar"
```

### Seçenek 4: proje skill'i (git üzerinden ekibinizle paylaşılır)

```bash
git clone https://github.com/ozkurtomer/tech-debt-radar.git .claude/skills/tech-debt-radar
rm -rf .claude/skills/tech-debt-radar/.git
git add .claude/skills/tech-debt-radar
```

### Kontrol

Yeni bir Claude Code oturumu açın ve *"Hangi skill'ler yüklü?"* diye sorun. Listede `tech-debt-radar` görünmeli.

git ile kurduysanız güncellemek için: `git -C ~/.claude/skills/tech-debt-radar pull`.

## 🚀 Kullanım

Claude ile normal konuşun. Skill şu tür ifadelerle devreye girer:

| Amaç | Türkçe | English |
|---|---|---|
| Tam tarama | "Teknik borç radarı çalıştır" | "Run the tech debt radar" |
| Notları bul | "Unutulan TODO'ları bul" | "Find the forgotten TODOs" |
| Önceliklendir | "Kodda biriken FIXME'leri önceliklendir" | "Prioritize the FIXMEs and HACKs" |
| Temizlik | "Hangi geçici çözümler kaldırılabilir?" | "Which workarounds can we delete?" |
| Kapsam | "Radarı sadece `src/Billing` için çalıştır" | "Run the radar only on `src/Billing`" |
| Issue | "TDR-001 ve TDR-004 için issue taslağı hazırla" | "Write issue drafts for TDR-001 and TDR-004" |
| Refactor | "TDR-002 için refactor adımlarını çıkar" | "Give me refactor steps for TDR-002" |
| Düzeltme | "TDR-007'yi düzelt" | "Fix TDR-007" |

Rapor, sorduğunuz dilde yazılır.

## 📊 Puanlama

```text
puan (0-100) = etiket + yaş + churn + yakın bug fix'ler + etki alanı + risk kelimeleri − cezalar
```

| Bileşen | Aralık | Örnek |
|---|---|---|
| Etiket | 0-22 | `BUG` 22, `FIXME`/`HACK` 20, `XXX` 18, `TEMP`/`WORKAROUND` 15, `TODO` 10 |
| Yaş (git blame) | 0-25 | 30 günden yeni 0 … 2 yıldan eski 25 |
| Churn / hotspot | 0-20 | Son 180 günde dosyaya dokunan commit sayısı, repo hotspot'uysa +2 |
| Yakın bug fix'ler | 0-10 | Dosyada veya modülünde `fix`/`bug`/`hotfix`/`revert` commit'leri |
| Etki alanı | 0-20 | güvenlik 20, ödeme 20, veri bütünlüğü 18, API 12, güvenilirlik 10, performans 8 |
| Risk kelimeleri | 0-10 | "bypass", "hardcoded", "race condition", "data loss", "acil", "güvenlik açığı" … |
| Cezalar | −3 ile −10 | kozmetik ifade, test veya doküman dosyası, zaten bir ticket ile takip ediliyor |

| Puan | Öncelik |
|---|---|
| 70-100 | 🔴 Kritik |
| 50-69 | 🟠 Yüksek |
| 30-49 | 🟡 Orta |
| 0-29 | ⚪ Düşük |

**Puanın üstünde çalışan kesin kurallar:**

- 🔴 Sık değişen bir dosyadaki 90 günden eski `FIXME`/`HACK`/`XXX`/`TEMP`/`WORKAROUND` **kritiktir**.
- 🔴 **Güvenlik, ödeme veya veri bütünlüğü** kodunda ağır bir etiket ya da riskli bir ifade **kritiktir**.
- 🟠 İş mantığını etkileyen kodda **90 günden uzun** süredir bekleyen bir `TODO` en az **yüksektir**.
- 🟡 **14 günden yeni** notlar, kozmetik notlar ve test/doküman notlarının üst sınırı vardır.
- 🧹 Süresi geçmiş tarihler, eskimiş "geçici" notlar ve kimsenin dokunmadığı dosyalardaki notlar **kaldırma adayı** olur; Claude silmeyi önermeden önce bunları doğrular.

Her maddenin `reasons` alanı vardır, böylece puanın nereden geldiğini her zaman görebilirsiniz. Dokuz örnekli tam kural seti: [`references/scoring-rubric.md`](references/scoring-rubric.md).

## 🛠 Tek başına CLI

`scripts/radar_scan.py`, Claude olmadan da script'lerde ve CI'da çalışır:

```bash
python3 scripts/radar_scan.py                                   # stdout'a JSON
python3 scripts/radar_scan.py ~/code/shop-api --format md --top 30
python3 scripts/radar_scan.py . --format csv --output debt.csv
python3 scripts/radar_scan.py . --min-priority high --since-days 365
python3 scripts/radar_scan.py . --bucket remove_candidate --format md
```

Tüm seçenekler için `python3 scripts/radar_scan.py --help` komutuna veya [İngilizce README](README.md#-standalone-cli)'ye bakın. GitHub Action kullanımı için yukarıdaki [GitHub Action](#-github-action) bölümüne bakın.

## ⚙️ Yapılandırma

İsteğe bağlı. Ekip kurallarını paylaşmak için taranan reponun köküne bir `.tech-debt-radar.json` dosyası koyun:

```json
{
  "extra_tags": ["TBD", "SECURITY"],
  "exclude": ["legacy/*", "*.generated.ts"],
  "since_days": 180,
  "critical_paths": ["src/Billing/*", "services/auth/*"],
  "domains": {
    "compliance": { "weight": 18, "keywords": ["audit", "kyc", "aml", "retention"] }
  }
}
```

| Anahtar | Anlamı |
|---|---|
| `tags` / `extra_tags` | Etiket listesini değiştirir veya genişletir. |
| `exclude` / `include` | Atlanacak veya sınırlanacak glob kalıpları (`*`, `/` karakterini de kapsar). |
| `exclude_dirs` / `allow_dirs` | Her yerde atlanacak klasör adları ya da varsayılanda atlanıp yine de taranacak olanlar (ör. Ruby'deki `bin`). |
| `since_days` | Varsayılan churn penceresi. |
| `critical_paths` | Her zaman iş açısından kritik sayılacak dosyalar (20 puan, kritik kuralına dahil). |
| `domains` | 1-20 ağırlıklı özel etki alanları; 18 ve üstü yüksek etkili sayılır. |

Tam örnek: [`examples/.tech-debt-radar.json`](examples/.tech-debt-radar.json).

## ❓ SSS

**Kodumu bir yere gönderiyor mu?** Tarayıcı yereldir; sadece dosyaları ve git metadata'sını okur. Claude Code, reponuzdaki herhangi bir görevde olduğu gibi raporu ve önemli maddelerin etrafındaki kodu okur. Başka bir servise bağlanılmaz. Bir yere yazan tek şeyler `radar_export.py --create` (GitHub veya Jira) ve GitHub Action'dır (PR yorumu, SARIF yükleme, trend dalı); onlar da sadece sizin ayarladığınız yerlere yazar.

**Kodumu değiştirir mi?** Siz istemedikçe hayır. Belirli bir maddeyi düzeltmesini isterseniz, notu çözen en küçük değişikliği yapar, yorumu aynı değişiklikte siler ve kolayca çalıştırılabiliyorsa testlerinizi koşar.

**CI'daki clone'um sığ (shallow).** Çalışır ama yaşlar alt sınır olur (`≥` ile gösterilir) ve churn eksik sayılır. Rapor bunu belirtir. Doğru sayılar için `fetch-depth: 0` veya `git fetch --unshallow` kullanın.

**Biz `@todo`, küçük harf `todo` ya da `TBD` yazıyoruz.** `--ignore-case` kullanın veya yazımı `.tech-debt-radar.json` içindeki `extra_tags` listesine ekleyin.

**Puan son söz mü?** Hayır. Tarayıcı hızlı ve açıklanabilir bir sezgiseldir. Claude önemli maddelerin kodunu okur ve bir maddeyi gerekçesini yazarak bir seviye yukarı veya aşağı taşıyabilir.

**Kişileri suçluyor mu?** Hayır. Raporlar kişilere değil commit'lere atıf yapar ve skill'e yazarları sıralamaması ya da teşhir etmemesi söylenmiştir. Her maddeye, iş yapabilecek birine ulaşsın diye tek bir *önerilen sahip* atanır; ama kişi bazında sıralama yoktur ve e-posta adresleri hiçbir çıktıda yer almaz.

## 🤝 Katkı

Katkılarınızı bekliyoruz: yeni yorum sözdizimleri, başka dillerde anahtar kelimeler, yanlış pozitif bildirimleri ve puanlama iyileştirmeleri. Başlamak için [CONTRIBUTING.md](CONTRIBUTING.md) dosyasını okuyun ve lütfen [Davranış Kuralları](CODE_OF_CONDUCT.md)'na uyun. Güvenlik bildirimleri için: [SECURITY.md](SECURITY.md).

Yeni misiniz? [good first issue](https://github.com/ozkurtomer/tech-debt-radar/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) etiketli işlerden birini seçin. Her biri neden gerektiğini, hangi dosyalara dokunulacağını ve ne zaman bitmiş sayılacağını anlatıyor.

```bash
python3 -m unittest discover -s tests -v
```

CI her push'ta radarı kendi kodu üzerinde de çalıştırır. Şu anki sonuç: **sıfır not**.

<a href="https://github.com/ozkurtomer/tech-debt-radar/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=ozkurtomer/tech-debt-radar" alt="Katkıda bulunanlar">
</a>

## ⭐ Yıldız geçmişi

<a href="https://star-history.com/#ozkurtomer/tech-debt-radar&Date">
  <img alt="Yıldız geçmişi grafiği" src="https://api.star-history.com/svg?repos=ozkurtomer/tech-debt-radar&type=Date" width="600">
</a>

## 📄 Lisans

[MIT](LICENSE). Kullanın, fork'layın, yayınlayın.
