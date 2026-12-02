# UMSKT-Mail

Installations-IDs aus POP3-Betreffzeilen mit UMSKT verarbeiten und per SMTP beantworten.

**Version:** 1.0.5  
**System:** Debian 13 (trixie), Python 3, systemd, debconf  
**Status:** Quellcode aus dem zuletzt getesteten Debian-Paket rekonstruiert; auf GitHub veröffentlicht, nicht live getestet.

## Funktionen

- Python 3 und SMTP-Versand mit optionalem STARTTLS
- `Date`- und `Message-ID`-Header sowie konfigurierbarer Absendername
- Automatisierung über `umsktmail.timer` und `umsktmail.service`
- Konfiguration über Debian debconf (`dpkg-reconfigure umsktmail`)

## Download und Installation

Fertiges Paket: [umsktmail_1.0.5_all.deb](https://github.com/arminmoradi96/umsktmail/releases/download/v1.0.5/umsktmail_1.0.5_all.deb) aus dem [Release v1.0.5](https://github.com/arminmoradi96/umsktmail/releases/tag/v1.0.5). Alle Versionen: [Releases](https://github.com/arminmoradi96/umsktmail/releases).

```bash
wget https://github.com/arminmoradi96/umsktmail/releases/download/v1.0.5/umsktmail_1.0.5_all.deb
sudo apt install ./umsktmail_1.0.5_all.deb
```

## Paket bauen

```bash
bash build-deb.sh
sudo apt install ./dist/umsktmail_1.0.5_all.deb
```

Zum erneuten Einrichten:

```bash
sudo DEBIAN_FRONTEND=readline dpkg-reconfigure -plow umsktmail
```

Testlauf und Protokoll:

```bash
sudo systemctl start umsktmail.service
sudo journalctl -u umsktmail.service -n 50 --no-pager -l
```

## Verhalten und Sicherheit

- Der Betreff muss nur die Installations-ID enthalten (Ziffern, wahlweise mit Bindestrichen oder Leerzeichen; ein vorangestelltes „Re:“ oder „AW:“ wird ignoriert). Bei anderem Betreff wird ein kurzer Hilfetext gesendet, ohne UMSKT aufzurufen.
- Pro Lauf werden bis zu 20 Nachrichten verarbeitet, die älteste zuerst. Eine Nachricht wird erst nach erfolgreichem Versand der Antwort gelöscht.
- Automatische Nachrichten (Unzustellbarkeitsmeldungen, Abwesenheitsnotizen, Mailinglisten, eigene Adresse) werden ohne Antwort gelöscht. Antworten tragen `Auto-Submitted: auto-replied`. Das verhindert Mailschleifen.
- Optional: erlaubte Absender in `/etc/umsktmail/allowed_senders.txt` eintragen (eine Adresse oder `@domain` pro Zeile; leer = alle erlaubt).
- Serverzertifikate werden bei POP3 und STARTTLS geprüft.
- Der Dienst läuft als eigener Systembenutzer `umsktmail`, nicht als root. Das UMSKT-Programm muss für diesen Benutzer ausführbar sein. Deshalb nicht in `/home` ablegen (dort hat der Dienst keinen Zugriff), sondern z. B. UMSKT unter `/usr/local/bin/umskt`.

## Zweck und rechtlicher Hinweis

Dieses Projekt ist für den Betrieb alter Windows-XP-Systeme gedacht, für die eine gültige Lizenz vorhanden ist, deren Aktivierung über die ursprünglichen Microsoft-Dienste aber nicht mehr möglich ist. Es ist kein Produkt von Microsoft und steht in keiner Verbindung zu Microsoft oder zum UMSKT-Projekt. Bitte nur im Rahmen der geltenden Lizenzbedingungen und Gesetze verwenden. Den Dienst nicht öffentlich für beliebige Absender betreiben, sondern über `allowed_senders.txt` einschränken.

*Purpose: operating legacy Windows XP systems with a valid licence whose original activation services are no longer available. Not affiliated with Microsoft or the UMSKT project. Use only in accordance with applicable licence terms and laws.*

## Quellcode

- `debian-package/usr/lib/`: Python-Anwendung
- `debian-package/usr/lib/systemd/system/`: systemd-Units
- `debian-package/DEBIAN/`: Paket-Metadaten und debconf-Installer
- `debian-package/etc/`: mitgelieferte Standarddateien, sofern vorhanden

## Voraussetzungen und Hinweise

Ein extern installiertes UMSKT-Programm wird vorausgesetzt. Es werden keine SMTP- oder POP3-Zugangsdaten im Repository veröffentlicht. Produktive Konfigurationen werden beim Installieren erzeugt und gehören nicht ins Git.

## Lizenz

MIT-Lizenz, Copyright (c) 2026 arminmoradi96. Siehe [LICENSE](LICENSE). Externe Abhängigkeiten behalten ihre eigenen Lizenzbedingungen.

Projektidee / Project idea: arminmoradi96. Entwicklung mit Unterstützung von OpenAI ChatGPT und Anthropic Claude / Development assisted by OpenAI ChatGPT and Anthropic Claude.
