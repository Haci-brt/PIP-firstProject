# PIP-firstProject
Experimental Project

## Proje kurulum asistanı

Ne yapmak istediğini yaz; asistan projeyi parçalara ayırır, her parça için uygun skill ve plugin'i bulur, inceler ve **tek onayla** hepsini kurar. [Superpowers](https://github.com/obra/superpowers) her projede sete eklenir.

```
Berberler için online randevu sitesi yapmak istiyorum, Next.js ve Postgres olsun
/asistan bu projeye ne lazım?
/asistan kurulu olanları göster
```

Kurulumdan sonra plugin'lerin yüklenmesi için `/reload-plugins` yaz ya da yeni oturum aç. Her projede kurulacak bileşenlerin listesi: `.claude/skills/asistan/data/temel.json`.

Katalog bileşenlerin kendisini değil, adını, açıklamasını ve kaynağını tutar. Güncel sayılar: `.claude/skills/asistan/data/ozet.json`.

| Etiket | Anlamı |
| --- | --- |
| `anthropic` | Anthropic'in kendi GitHub depoları |
| `dizin` | Claude Code'un yerleşik Anthropic plugin dizini, commit'e sabit |
| `liste` | Bilinen "awesome" listelerinde geçen depo, denetlenmemiş |
| `topluluk` | Diğer herkese açık depolar, denetlenmemiş |

Risk taraması yalnız bilinen kalıpları arar; temiz çıkması bileşenin güvenli olduğunu kanıtlamaz. Kurulan her bileşenin kendi lisansı geçerlidir.

### Asistansız kullanım

```bash
K=.claude/skills/asistan/scripts/katalog.py
python3 $K ara "pdf form" "nextjs app router" -n 5
python3 $K incele anthropics/skills:skills/pdf
python3 $K kur --temel anthropics/skills:skills/pdf
python3 $K --proje ../baska-proje kur --temel
python3 $K kaldir anthropics/skills:skills/pdf
```

Kataloğu yenilemek için: `python3 .claude/skills/asistan/scripts/katalog_olustur.py --onbellek /tmp/katalog` (on binlerce depo tarar; bir saati bulabilir, yaklaşık 10 GB geçici disk ister).

Skill üst verisinin bir kısmı [claude-skill-registry](https://github.com/majiayu000/claude-skill-registry) ve [agent-skills-corpus](https://github.com/lawrence3699/agent-skills-corpus) projelerinden gelir. İlkinin zararlı içerik bildirilen depolar için tuttuğu engel listesi de uygulanır; o depolar kataloğa alınmaz.
