import duckdb
import re
import pandas as pd

con = duckdb.connect("adrea.duckdb")

# ============================================================
# T11 — PARTIE A : Normalisation du pays
# ============================================================

# Dictionnaire des variantes connues de France → 'FR'
VARIANTES_FRANCE = {'fr', 'fra', 'france', 'f', 'francia', 'frankrijk', 'la france', 'frankreich'}

# Dictionnaire de normalisation ISO pour quelques pays courants
ISO_PAYS = {
    'belgique': 'BE', 'belgië': 'BE', 'belgium': 'BE',
    'espagne': 'ES', 'spain': 'ES', 'españa': 'ES',
    'allemagne': 'DE', 'germany': 'DE', 'deutschland': 'DE',
    'italie': 'IT', 'italy': 'IT', 'italia': 'IT',
    'suisse': 'CH', 'switzerland': 'CH', 'schweiz': 'CH',
    'luxembourg': 'LU',
    'pays-bas': 'NL', 'netherlands': 'NL',
    'royaume-uni': 'GB', 'uk': 'GB', 'united kingdom': 'GB',
}

def t11_normaliser_pays(pays):
    """
    Normalise le champ pays vers un code ISO 2 lettres.
    Retourne 'FR' pour toutes les variantes de France,
    None si vide, code ISO pour les autres pays connus,
    ou la valeur nettoyée en majuscules sinon.
    """
    if pays is None or str(pays).strip() == '':
        return None
    pays_clean = str(pays).strip().lower()
    # Toutes les variantes France → 'FR'
    if pays_clean in VARIANTES_FRANCE:
        return 'FR'
    # Autres pays connus → code ISO
    if pays_clean in ISO_PAYS:
        return ISO_PAYS[pays_clean]
    # Valeur déjà en code ISO (2 lettres) → majuscules
    return pays.strip().upper()


# ── Tests T11 Partie A ──────────────────────────────────────
print("=" * 60)
print("TESTS T11 — Partie A : normaliser_pays")
print("=" * 60)
tests_pays = ['FR', 'FRA', 'france', 'FRANCE', 'F', 'Francia', 'Frankrijk', '', 'BE', 'Belgique']
for val in tests_pays:
    print(f"  '{val}' → '{t11_normaliser_pays(val)}'")


# ============================================================
# T11 — PARTIE B : Classification géographique par zone
# ============================================================

def t11_classifier_zone(code_postal):
    """
    Classe un code postal français en zone géographique.
    Retourne METRO, CORSE, DOM, TOM ou INCONNU.
    """
    if code_postal is None or str(code_postal).strip() == '':
        return 'INCONNU'
    cp = str(code_postal).strip()
    # Le CP doit faire exactement 5 chiffres
    if not re.fullmatch(r'\d{5}', cp):
        return 'INCONNU'
    dept = int(cp[:2])
    val_cp = int(cp)
    # Corse : 20000–20999
    if 20000 <= val_cp <= 20999:
        return 'CORSE'
    # DOM : 971xx à 976xx
    if 971 <= int(cp[:3]) <= 976:
        return 'DOM'
    # TOM : 980xx à 989xx
    if 980 <= int(cp[:3]) <= 989:
        return 'TOM'
    # France métropolitaine : départements 01–95 hors 20
    if 1 <= dept <= 95 and dept != 20:
        return 'METRO'
    return 'INCONNU'


# ── Tests T11 Partie B ──────────────────────────────────────
print("\n" + "=" * 60)
print("TESTS T11 — Partie B : classifier_zone")
print("=" * 60)
tests_cp = ['75001', '20100', '97100', '98714', '00000', '', None, '69003', '13001', '97600']
for val in tests_cp:
    print(f"  '{val}' → '{t11_classifier_zone(val)}'")

# ── Application sur toute la table silver ───────────────────
print("\nRépartition par zone sur silver_adresses_cleaned :")
df_silver = con.execute("SELECT code_postal FROM silver.silver_adresses_cleaned").df()
df_silver['zone'] = df_silver['code_postal'].apply(t11_classifier_zone)
print(df_silver['zone'].value_counts().to_string())


# ============================================================
# T12 — Nettoyage des numéros de voie aberrants
# ============================================================

def t12_valider_numero_voie(num_voie):
    """
    Valide et normalise un numéro de voie.
    Retourne le numéro normalisé (ex: '15bis') si valide,
    None si '0', '00', > 9999 ou malformé.
    Suffixes acceptés : bis, ter, a, b, c, d.
    """
    if num_voie is None or str(num_voie).strip() == '':
        return None
    s = str(num_voie).strip()
    # Normalise les espaces entre numéro et suffixe
    s = re.sub(r'\s+', '', s)
    # Extraction numéro + suffixe optionnel
    match = re.fullmatch(r'(\d+)(bis|ter|[a-dA-D])?', s, re.IGNORECASE)
    if not match:
        return None
    num = int(match.group(1))
    suffixe = match.group(2) or ''
    # Valider la plage
    if num == 0 or num > 9999:
        return None
    # Normaliser : numéro + suffixe en minuscules
    return str(num) + suffixe.lower()


# ── Tests T12 ───────────────────────────────────────────────
print("\n" + "=" * 60)
print("TESTS T12 — valider_numero_voie")
print("=" * 60)
tests_num = ['15', '72ter', '12BIS', '0', '00', '99999', '15 bis', 'A', '']
for val in tests_num:
    print(f"  '{val}' → '{t12_valider_numero_voie(val)}'")


# ============================================================
# T13 — Standardisation des compléments d'adresse
# ============================================================

# Patterns pour chaque mot-clé de complément
PATTERNS_COMPLEMENT = [
    # (pattern regex, remplacement normalisé)
    (r'\b(b[âa]t\.?|batiment|b[âa]timent)\b', 'Bâtiment'),
    (r'\b(appt?\.?|appartement)\b',             'Appartement'),
    (r'\b(r[ée]s\.?|r[ée]sidence)\b',           'Résidence'),
    (r'\b(esc\.?|escalier)\b',                   'Escalier'),
]

def t13_standardiser_complement(complement):
    if complement is None or str(complement).strip() == '':
        return ''
    result = str(complement).strip()
    # Supprime les points collés aux abréviations avant de remplacer
    result = re.sub(r'\b(b[âa]t\.?|batiment|b[âa]timent)\b\.?', 'Bâtiment', result, flags=re.IGNORECASE)
    result = re.sub(r'(appt?\.?|appartement)\.?\s*', 'Appartement ', result, flags=re.IGNORECASE)
    result = re.sub(r'\b(r[ée]s\.?|r[ée]sidence)\b\.?', 'Résidence', result, flags=re.IGNORECASE)
    result = re.sub(r'\b(esc\.?|escalier)\b\.?', 'Escalier', result, flags=re.IGNORECASE)
    mots = result.split()
    mots_final = []
    for mot in mots:
        if mot in ('Bâtiment', 'Appartement', 'Résidence', 'Escalier'):
            mots_final.append(mot)
        else:
            mots_final.append(mot.capitalize())
    return ' '.join(mots_final)


# ── Tests T13 ───────────────────────────────────────────────
print("\n" + "=" * 60)
print("TESTS T13 — standardiser_complement")
print("=" * 60)
tests_comp = ['bat A', 'BÂT. A', 'appt 14', 'APPT14', 'rés les Pins', 'esc B', '']
for val in tests_comp:
    print(f"  '{val}' → '{t13_standardiser_complement(val)}'")


# ============================================================
# T14 — Score de complétude de l'adresse
# ============================================================

def t14_score_completude(row):
    """
    Calcule un score de complétude de 0 à 100 pour une adresse.
    Basé sur 7 champs pondérés selon l'énoncé.
    """
    score = 0

    # code_postal : renseigné ET valide (5 chiffres) → 20 pts
    cp = row.get('code_postal', '') or ''
    if re.fullmatch(r'\d{5}', str(cp).strip()):
        score += 20

    # libelle_commune : renseigné → 15 pts
    commune = row.get('libelle_commune', '') or row.get('ville_src', '') or ''
    if str(commune).strip():
        score += 15

    # num_voie : renseigné ET validé par T12 → 15 pts
    num_voie = row.get('num_voie', '') or ''
    if t12_valider_numero_voie(str(num_voie).strip()):
        score += 15

    # type_voie : renseigné → 10 pts
    type_voie = row.get('type_voie', '') or ''
    if str(type_voie).strip():
        score += 10

    # nom_voie : renseigné et longueur > 2 → 15 pts
    nom_voie = row.get('nom_voie', '') or ''
    if len(str(nom_voie).strip()) > 2:
        score += 15

    # latitude + longitude : les deux renseignés → 15 pts
    lat = row.get('latitude_src', None)
    lon = row.get('longitude_src', None)
    if lat is not None and lon is not None and str(lat).strip() and str(lon).strip():
        try:
            float(lat); float(lon)
            score += 15
        except:
            pass

    # code_insee : renseigné → 10 pts
    code_insee = row.get('code_insee', '') or ''
    if str(code_insee).strip():
        score += 10

    return score


# ── Application T14 sur la table silver ─────────────────────
print("\n" + "=" * 60)
print("T14 — Score de complétude appliqué sur silver")
print("=" * 60)

df = con.execute("SELECT * FROM silver.silver_adresses_cleaned").df()
df['score_completude'] = df.apply(t14_score_completude, axis=1)

# Distribution par tranches
print("\nDistribution des scores :")
tranches = [
    ('0-25',   (df['score_completude'] <= 25).sum()),
    ('26-50',  ((df['score_completude'] > 25) & (df['score_completude'] <= 50)).sum()),
    ('51-75',  ((df['score_completude'] > 50) & (df['score_completude'] <= 75)).sum()),
    ('76-100', (df['score_completude'] > 75).sum()),
]
for tranche, nb in tranches:
    print(f"  {tranche:>8} : {nb:>6} lignes ({nb/len(df)*100:.1f}%)")

# Score moyen par source
print("\nScore moyen par source :")
print(df.groupby('source')['score_completude'].mean().round(1).to_string())

# 5 lignes avec le score le plus bas
print("\n5 lignes avec le score le plus bas :")
cols_affich = ['adresse_norm', 'code_postal', 'ville_src', 'num_voie',
               'type_voie', 'nom_voie', 'latitude_src', 'code_insee', 'source', 'score_completude']
cols_affich = [c for c in cols_affich if c in df.columns]
print(df.nsmallest(5, 'score_completude')[cols_affich].to_string())


# ============================================================
# EXERCICE 3 — T15 : Déduplication inter-sources
# ============================================================

print("\n" + "=" * 60)
print("EXERCICE 3.1 — Paires potentielles (même CP + même num_voie)")
print("=" * 60)

# Requête SQL : paires de sources différentes avec même CP et num_voie
paires = con.execute("""
    SELECT a.code_postal, a.num_voie,
           a.source AS source_a, b.source AS source_b,
           COUNT(*) AS nb_paires
    FROM silver.silver_adresses_cleaned a
    JOIN silver.silver_adresses_cleaned b
      ON a.code_postal = b.code_postal
     AND a.num_voie = b.num_voie
     AND a.source < b.source
     AND a.num_voie IS NOT NULL AND a.num_voie != ''
    GROUP BY a.code_postal, a.num_voie, a.source, b.source
    ORDER BY nb_paires DESC
    LIMIT 10
""").df()
print(f"Top 10 des paires potentielles inter-sources :")
print(paires.to_string())

total_paires = con.execute("""
    SELECT COUNT(*)
    FROM silver.silver_adresses_cleaned a
    JOIN silver.silver_adresses_cleaned b
      ON a.code_postal = b.code_postal
     AND a.num_voie = b.num_voie
     AND a.source < b.source
     AND a.num_voie IS NOT NULL AND a.num_voie != ''
""").fetchone()[0]
print(f"\nNombre total de paires potentielles : {total_paires}")


print("\n" + "=" * 60)
print("EXERCICE 3.2 — Déduplication fuzzy CRM vs PORTAIL")
print("=" * 60)

try:
    import jellyfish
except ImportError:
    print("⚠ jellyfish non installé. Lance : pip install jellyfish")
    import sys; sys.exit(1)

def t15_dedup_inter_sources(df):
    """
    Détecte les doublons inter-sources entre CRM et PORTAIL.
    Stratégie :
      1. Blocking par code_postal pour limiter les comparaisons
      2. Dans chaque bloc, compare CRM vs PORTAIL uniquement
      3. Jaro-Winkler >= 0.92 sur nom_voie + numéro de voie identique
      4. Conserve la fiche avec le meilleur score BAN (latitude renseignée)
    """
    crm     = df[df['source'] == 'CRM'].copy()
    portail = df[df['source'] == 'PORTAIL'].copy()
    doublons = []

    # Blocking par code_postal
    codes_postaux = set(crm['code_postal'].dropna()) & set(portail['code_postal'].dropna())

    for cp in codes_postaux:
        bloc_crm     = crm[crm['code_postal'] == cp]
        bloc_portail = portail[portail['code_postal'] == cp]

        for _, row_crm in bloc_crm.iterrows():
            nom_crm = str(row_crm.get('nom_voie', '') or '').strip()
            num_crm = str(row_crm.get('num_voie', '') or '').strip()
            if not nom_crm:
                continue

            for _, row_portail in bloc_portail.iterrows():
                nom_portail = str(row_portail.get('nom_voie', '') or '').strip()
                num_portail = str(row_portail.get('num_voie', '') or '').strip()
                if not nom_portail:
                    continue

                # Vérifier que les numéros de voie sont identiques
                if num_crm != num_portail:
                    continue

                # Score Jaro-Winkler sur le nom de voie
                score = jellyfish.jaro_winkler_similarity(nom_crm.lower(), nom_portail.lower())

                if score >= 0.92:
                    doublons.append({
                        'adresse_crm':     row_crm['adresse_norm'],
                        'adresse_portail': row_portail['adresse_norm'],
                        'nom_voie_crm':    nom_crm,
                        'nom_voie_portail':nom_portail,
                        'num_voie':        num_crm,
                        'code_postal':     cp,
                        'score_jw':        round(score, 4),
                        # On garde la fiche avec GPS (meilleur score BAN)
                        'a_conserver':     'CRM' if pd.notna(row_crm.get('latitude_src')) else 'PORTAIL',
                    })

    return pd.DataFrame(doublons)


# Sous-ensemble : 500 CRM + 500 PORTAIL
df_crm     = df[df['source'] == 'CRM'].head(500)
df_portail = df[df['source'] == 'PORTAIL'].head(500)
df_sample  = pd.concat([df_crm, df_portail], ignore_index=True)

print("Application sur 500 CRM + 500 PORTAIL...")
df_doublons = t15_dedup_inter_sources(df_sample)

print(f"\nNombre de doublons inter-sources détectés : {len(df_doublons)}")

if not df_doublons.empty:
    print("\n5 paires les plus similaires :")
    print(df_doublons.nlargest(5, 'score_jw')[
        ['adresse_crm', 'adresse_portail', 'num_voie', 'code_postal', 'score_jw', 'a_conserver']
    ].to_string())

# Commentaire sur les faux positifs :
# Les faux positifs peuvent survenir quand deux rues différentes ont un nom très proche
# (ex: "Rue du Moulin" vs "Rue des Moulins" dans le même CP).
# Pour les éviter : vérifier en plus le code_insee, et utiliser un seuil plus élevé (0.95).

print("\n✅ transformations_v2.py terminé.")
con.close()