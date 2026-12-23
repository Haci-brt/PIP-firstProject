# PIP-firstProject
Experimental Project

## Skill ve plugin asistanı

Projede, herkese açık Claude skill ve plugin'lerinin aranabilir bir kataloğu ile ihtiyaca göre seçip kuran bir asistan var. Claude Code'u bu klasörde açıp yazman yeterli:

```
/asistan React projeme test yazmak istiyorum
/asistan bu projeye ne lazım?
/asistan kurulu olanları göster
```

Asistan katalogda arar, en fazla üç aday önerir, seçileni indirip içeriğini ve riskli kalıpları gösterir, **onayından sonra** projeye kurar.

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
python3 $K ara "pdf form" -n 5
python3 $K incele anthropics/skills:skills/pdf
python3 $K kur anthropics/skills:skills/pdf
python3 $K kaldir anthropics/skills:skills/pdf
```

Kataloğu yenilemek için: `python3 .claude/skills/asistan/scripts/katalog_olustur.py --onbellek /tmp/katalog` (on binlerce depo tarar; bir saati bulabilir, yaklaşık 10 GB geçici disk ister).

Skill üst verisinin bir kısmı [claude-skill-registry](https://github.com/majiayu000/claude-skill-registry) ve [agent-skills-corpus](https://github.com/lawrence3699/agent-skills-corpus) projelerinden gelir. İlkinin zararlı içerik bildirilen depolar için tuttuğu engel listesi de uygulanır; o depolar kataloğa alınmaz.
