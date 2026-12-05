# NewsMAN Onboarding: cum funcționează

Din linkul site-ului unui client, aplicația face materialele de pornire în NewsMAN, gata de importat:

- **Formular:** pop-up sau formular fix, cu fereastra de mulțumire, pagina de confirmare și emailul de confirmare.
- **Automatizare:** coș abandonat (3 emailuri) pentru magazine online, serie de bun venit pentru celelalte site-uri.
- **Newsletter:** un draft de bun venit, cu subiect.

Toate sunt fișiere JSON în formatul NewsMAN / Beefree, care se importă direct și se pot edita apoi în editor.

## Părțile aplicației

| Parte | Unde | Ce face |
|---|---|---|
| Pagina aplicației (JavaScript) | `docs/`, pe GitHub Pages | Lista de clienți, căutare, filtre, Generează / Recitește / Editează / Șterge, progresul, previzualizarea pe desktop și mobil, descărcarea. |
| Generatorul (Python) | `nzm/`, rulat de GitHub Actions | Citește site-ul, stabilește brandul (logo, culori, meniu, banner, produse, contact, rețele sociale), scrie fișierele JSON și le verifică. |
| Worker-ul (JavaScript) | `worker/`, pe Cloudflare | Verifică parola, pornește generarea pe GitHub fără ca tokenul să ajungă în pagină, vorbește cu brand fetch NewsMAN și primește răspunsul lui. Toate secretele stau doar aici. |
| Template-uri | `templates/` | Exporturile NewsMAN de bază (pop-up, formular fix, emailuri), peste care se pune brandul. |
| Texte | `texte/` | Variantele de texte. Fiecare client primește automat una dintre ele. |

## Ce se întâmplă la „Generează”

1. Pagina trimite linkul la worker, iar worker-ul pornește workflow-ul **Onboarding** pe GitHub.
2. Worker-ul cere în paralel analiza brandului de la **brand fetch NewsMAN** (serviciul lui Adrian Mănucă). Răspunsul vine prin webhook la worker, care îl pune în `inbox/`. Workflow-ul îl așteaptă până la 4 minute. Dacă nu vine, merge mai departe doar cu citirea site-ului.
3. Generatorul citește și el site-ul, combină cele două surse, construiește fișierele și le verifică (structură Beefree, imagini care se încarcă, linkuri).
4. Rezultatul se salvează în `docs/clients/<client>/`, iar lista se actualizează. Mai multe generări pot rula deodată.
5. Pagina arată progresul în procente, care se păstrează și după reîncărcare. La final apare clientul sus în listă.

**Brand fetch NewsMAN (Adrian):** un serviciu NewsMAN separat care analizează un site și întoarce identitatea brandului: nume, logo, culori, descriere și imagini. Aplicația îl folosește ca sursă principală pentru brand și completează din site ce lipsește (meniu, produse, linkuri, contact). Dacă serviciul nu răspunde, aplicația merge mai departe doar cu citirea site-ului.

**Import manual:** unele site-uri blochează citirea automată. Butonul din bara de bookmark-uri preia atunci pagina din browserul tău și o trimite aplicației. Funcționează doar pe calculator, nu pe telefon. Dacă un site blocat se recitește fără Import manual, varianta bună existentă rămâne neatinsă.

## Reguli stabilite

- **Imagini:** nu se găzduiește nimic la noi. Logo-ul, banner-ul și pozele secțiunilor se iau direct de pe site-ul clientului. Serviciul public images.weserv.nl se folosește doar când nu se poate altfel: format nepotrivit pentru email (SVG, WebP), logo alb care trebuie inversat ca să se vadă pe fundal alb, sau poze de produs aduse la pătrat, ca să fie toate egale. Dacă dispare o imagine, motivul e la client.
- **Logo lipsă:** numele brandului, scris îngroșat în culoarea brandului și cu link spre site. În pop-up și în fereastra de mulțumire rămâne plicul din template, cu butonul și X-ul în culoarea lui.
- **Fonturi:** Arial peste tot, ca să arate la fel în editor, în Gmail și pe site.
- **Mobil:** imaginile produselor ocupă toată lățimea, iar numele și butonul produsului sunt centrate. Meniul e un bloc de meniu Beefree.
- **Texte alternative:** pe toate imaginile, în limba clientului (română sau engleză).
- **Fără urme tehnice în emailuri:** nicio adresă github.io și nimic găzduit de noi.
- **Erori:** o generare eșuată contează ca modificare. Clientul urcă în listă, iar eroarea rămâne pe card până la prima generare reușită. Fișierele de dinainte rămân valabile.

## Păstrare și curățenie

- Clienții se păstrează **30 de zile** de la ultima generare. Fiecare card arată câte zile au mai rămas.
- Workflow-ul **Curățenie** rulează în fiecare noapte. Se poate porni și manual din Actions → Curățenie → Run workflow. Ce face:
  - șterge clienții mai vechi de 30 de zile;
  - strânge tot istoricul repo-ului într-un singur commit;
  - șterge rulările vechi din Actions, pentru că titlurile lor conțin adresele site-urilor.
- Toate commit-urile, inclusiv cele automate, sunt pe numele proprietarului repo-ului.

## Secrete

Repo-ul e public, așa că aici nu stă nimic secret. Parola aplicației, tokenul GitHub și cheile brand fetch stau doar în Cloudflare (worker → Settings → Variables and Secrets). Numele lor și ce face fiecare sunt în `worker/README.md`. Valorile se țin separat, în afara GitHub.
