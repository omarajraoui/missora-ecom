from pathlib import Path
from html import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'Greg_Ecom_Synthese_Strategique_Pour_Agent.pdf'
for name,file in [('DV','DejaVuSans.ttf'),('DVB','DejaVuSans-Bold.ttf')]:
    pdfmetrics.registerFont(TTFont(name,'/usr/share/fonts/truetype/dejavu/'+file))
pdfmetrics.registerFontFamily('DV',normal='DV',bold='DVB',italic='DV',boldItalic='DVB')
INK=colors.HexColor('#17263A'); BLUE=colors.HexColor('#195E8A'); GRAY=colors.HexColor('#526172'); PALE=colors.HexColor('#EEF4F8')
styles={
 'title':ParagraphStyle('title',fontName='DVB',fontSize=27,leading=33,textColor=INK,spaceAfter=15),
 'h':ParagraphStyle('h',fontName='DVB',fontSize=17,leading=22,textColor=INK,spaceAfter=12),
 'sub':ParagraphStyle('sub',fontName='DVB',fontSize=11,leading=15,textColor=BLUE,spaceBefore=10,spaceAfter=6),
 'p':ParagraphStyle('p',fontName='DV',fontSize=9.4,leading=14,spaceAfter=8,textColor=INK),
 'small':ParagraphStyle('small',fontName='DV',fontSize=8,leading=11,spaceAfter=6,textColor=GRAY),
 'cell':ParagraphStyle('cell',fontName='DV',fontSize=8.2,leading=11,textColor=INK),
}
story=[]
def p(t,style='p'): story.append(Paragraph(t,styles[style]))
def h(t): p(t,'sub')
def bullet(t): p('• '+t)
def page(title):
    if story: story.append(PageBreak())
    p(title,'h')
def table(rows,widths):
    cells=[[Paragraph(escape(str(v)),styles['cell']) for v in row] for row in rows]
    t=Table(cells,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),1,BLUE),('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#DCE4EB')),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story.append(t); story.append(Spacer(1,10))
def note(t):
    t=Table([[Paragraph(t,styles['p'])]],colWidths=[475]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#DCE4EB')),('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),5)]));story.append(t);story.append(Spacer(1,10))

p('Greg Ecom<br/>Chiffres, essais et leçons','title')
p('Synthèse stratégique à transmettre à un agent de développement','sub')
p('Projet Vinted et e-commerce · Priorité wellness · 2 décembre 2026','small')
note('<b>Conclusion centrale.</b> Tester une offre, mesurer sa contribution réelle, arrêter les essais insuffisants, puis développer progressivement les offres rentables. L’automatisation sert à rendre ce processus plus rapide et vérifiable ; elle ne remplace pas la preuve de ventes rentables.')
h('Contexte du projet destinataire')
p('Omar souhaite développer une plateforme couvrant deux activités : achat-revente de seconde main sur Vinted ; e-commerce en dropshipping ou achat en gros, puis éventuellement marque propre. Le wellness devient la priorité e-commerce. Le budget historique de démarrage et de test est de <b>500 € au total</b>, sans nouvelle modification confirmée.')
p('La plateforme envisagée couvre market intelligence, sourcing, classement des opportunités, fiches produits, ventes, commandes et finances. La stack proposée reste provisoire : Python/FastAPI, Next.js, WooCommerce, PostgreSQL, Polars/DuckDB, IA et Docker Compose. Aucun produit rentable n’a encore été validé.')
h('Base documentaire et niveau de preuve')
p('Cette synthèse exploite les 116 transcriptions locales de vidéos @greg.ecom publiées du 19 juillet 2025 au 8 novembre 2026. Les résultats sont <b>déclarés par Greg et non audités</b>. Les sous-titres contiennent des erreurs. Les dates de publication diffèrent parfois des journées économiques racontées.')
p('Les montants recalculés sont des vérifications arithmétiques des postes transcrits, pas une validation des ventes. Les propositions de MVP et les implications pour Vinted/wellness sont notre analyse ; Greg ne valide pas ces stratégies.')
h('Ce que le corpus permet de comprendre')
bullet('Un modèle de paniers élevés, acquis surtout via Google Shopping, avec plusieurs boutiques testées.')
bullet('Trois arrêts confirmés parmi les cinq premières boutiques, puis de nouveaux essais aux résultats très différents.')
bullet('Une croissance du CA qui finit par dépasser largement celle du résultat.')
p('Les niches, fournisseurs, modalités logistiques complètes et données brutes de campagnes ne sont pas fournis. Aucun accès API actuel n’est vérifié dans ce document.','small')

page('1 Le modèle et les premières expérimentations')
h('Produits et acquisition')
p('Greg décrit des boutiques Shopify en marque blanche, dans un contexte présenté comme du dropshipping. Il déclare Google Ads comme seule source de trafic et utilise surtout Google Shopping. Son angle consiste à capter une intention d’achat existante plutôt qu’à produire continuellement des créations publicitaires sociales.')
p('Il annonce viser des produits à <b>100 € minimum</b>. Les exemples unitaires récurrents sont autour de 300 à 650 €, avec aussi de plus petits articles. Il évoque des marges de 35 à 50 %, sans définition stable des charges incluses. Le corpus ne justifie pas de traiter ces taux comme des marges nettes garanties.')
h('Juillet 2025 et le produit à 500 €')
p('Objectif public : 25 000 € de CA mensuel. Il déclare 14 244 € le mois précédent. Un produit repéré chez la concurrence est ajouté à sa boutique, puis sa page est retravaillée : visuels et éléments de réassurance.')
table([['Publication','CA','Publicité','Événement rapporté'],['21 juillet 2025','709 €','105 €','Campagne laissée en fonctionnement'],['22 juillet','1 054 €','80 €','Première vente du nouveau produit à 500 €'],['23 juillet','214 €','160 €','Travail sur la page produit'],['24 juillet','1 950 €','117 €','Trois ventes du produit à 500 €']],[90,65,65,255])
p('Il attribue une partie de la progression à sa page. Ce récit n’isole pas son effet : trafic, calendrier et campagne changent aussi. Il faut donc retenir une hypothèse à tester, pas une causalité démontrée.')
h('Blocages et redémarrage')
p('En août, Google désapprouve le produit à 500 €. Greg le retire pour éviter un nouveau blocage. Deux autres produits trouvés chez ses concurrents sont ajoutés ; il annonce que les deux se vendent.')
p('Dans une vidéo publiée le 9 décembre 2025, il raconte une suspension de compte Google impossible à résoudre et une perte de dynamique de sa boutique. Il relance un autre shop. Les épisodes diffusés ensuite racontent, selon lui, des journées antérieures.')
h('Résultats historiques revendiqués')
p('En août 2026, il affirme que sa boutique a réalisé 70 000 € sur novembre et décembre, puis 180 000 € sur neuf mois, avec plus de 22 000 € de publicité et environ 35 % de marge, soit 63 000 € selon son calcul. Le détail des charges de cette période ne permet pas de confirmer ce « net ».')
note('<b>Leçon.</b> Observer la concurrence, améliorer l’offre et limiter la dépendance à un seul produit. Une boutique qui a fonctionné reste exposée au canal d’acquisition et ne retrouve pas nécessairement ses performances après une interruption.')

page('2 Le test de cinq boutiques A à E')
p('Les cinq boutiques sont lancées autour du 30 juillet 2026. Greg conserve les lettres pour masquer leurs identités et niches. Les résultats finaux rapportés distinguent trois arrêts et deux boutiques poursuivies.')
table([['Boutique','Résultat rapporté','Décision'],['D','0 vente en 18 jours ; environ 249 € de publicité','Arrêt'],['E','2 ventes en 3 semaines ; environ 320 € de publicité ; perte finale de 97 € annoncée','Arrêt'],['A','4 ventes ; CA 705 € ; publicité 524 € ; produits 229 €','Arrêt'],['C','Démarrage en presque 2 semaines, puis ventes régulières','Conservée'],['B','Première vente vers le jour 5, puis meilleure progression','Conservée et développée']],[55,330,90])
h('Ce que signifient les 395 € de pertes')
p('Pour A : <b>705 − 524 − 229 = −48 €</b>, avant d’éventuels autres frais. D, E et A donnent environ 249 + 97 + 48 = 394 € de pertes, arrondies à 395 € par Greg.')
note('<b>395 € n’est pas le capital nécessaire au lancement.</b> C’est une perte finale déclarée après les ventes des boutiques arrêtées. Ce chiffre n’intègre pas nécessairement tout le temps de travail et toutes les dépenses de lancement. Les dépenses et besoins de trésorerie ont été supérieurs à cette perte nette.')
h('Budget annoncé et dépense réelle')
p('Greg évoque des budgets configurés autour de 50 €/jour et des boutiques qui n’en dépensent qu’une partie. Les 1 000 à 1 400 € de publicité sur deux semaines mentionnés dans le premier bilan semblent concerner le groupe de cinq boutiques. L’ancien PDF les attribue trop affirmativement par boutique.')
h('La sélection n’est pas un taux de réussite universel')
p('Trois boutiques sont arrêtées et deux sont conservées. Cela décrit cet essai particulier ; cinq boutiques ne permettent pas d’estimer une probabilité générale de succès ni de prévoir les résultats d’Omar.')
h('Quelques ventes ne suffisent pas')
p('A et E vendent, mais trop peu pour justifier leur poursuite selon Greg. Une vente isolée peut réduire les pertes sans établir une activité rentable et répétable. Un moteur d’opportunités doit donc séparer première vente, contribution positive, régularité et capacité de réapprovisionnement.')

page('3 Progression de B et nouveaux essais F G H')
table([['Ancienneté de B','CA cumulé annoncé'],['28 jours environ','10 000 €'],['42 à 43 jours','20 000 €'],['53 jours','30 000 €'],['67 jours','40 000 €'],['80 jours','50 000 €'],['94 jours','60 000 €']],[170,305])
p('À environ 45 jours, B compte 48 ventes et un peu plus de 23 000 € de CA ; C compte 37 ventes et environ 14 500 €. Les jalons sont arrondis et présentent de petits écarts d’un épisode à l’autre.')
h('F lancée le 18 septembre 2026')
p('Première vente autour du jour 5, à 350 €. Après 13 jours : cinq ventes, 1 760 € de CA et 690 € de résultat intermédiaire annoncé. Elle atteint environ 5 000 € au jour 26 et 10 000 € au jour 42.')
p('Augmenter le budget configuré ne fait pas immédiatement augmenter les dépenses. F reste longtemps vers 25–27 €/jour, puis passe autour de 64–66 €/jour après des ajustements. Dépense possible, demande disponible et rentabilité doivent être suivies séparément.')
h('G et H lancées ensemble en octobre')
table([['Comparaison','G','H'],['Vers 5 jours','224 visites, 114 € de publicité, aucune vente','3 ventes, 580 € de CA'],['Vers 10 jours','Aucune vente ; −301 € annoncés','8 ventes ; +637 € annoncés'],['Vers 15 jours','1 vente ; −285 € annoncés','14 ventes ; plus de 1 000 € annoncés']],[100,190,185])
p('G réalise sa première vente autour du treizième jour puis reste irrégulière. Dans la dernière vidéo du corpus, le verdict reste annoncé pour plus tard. Il ne faut donc pas présenter G comme un quatrième échec définitivement acté.')
note('<b>État confirmé par le récit :</b> A/D/E arrêtées ; B/C/F fonctionnent selon ses déclarations ; H paraît encourageante ; G reste en difficulté. Le guide historique affirmant quatre échecs sur huit dépasse les éléments disponibles.')

page('4 Les comptes et le coût de la croissance')
p('Les chiffres quotidiens retirent généralement publicité et produits. Les bilans plus complets retirent aussi la TVA, les outils et parfois d’autres postes. Ces deux définitions ne doivent pas être comparées comme si elles étaient identiques.')
p('Exemple quotidien : <b>940 − 313 − 36 = 591 €</b>. Ce reste précède les autres charges non incluses ; il ne constitue pas un bénéfice complet.')
table([['Poste','Septembre 2026','Octobre 2026'],['Ventes','42 768 €','54 942 €'],['TVA soustraite dans son bilan','−7 128 €','−9 157 €'],['Publicité','−6 313 €','−9 871 €'],['Produits','−16 983 €','−22 883 €'],['Frais et outils','−1 362 €','−1 729 €'],['Rétrofacturation distincte','−415 €','Non détaillée séparément'],['Reste recalculé','10 567 €','11 302 €'],['Reste / CA déclaré','24,7 %','20,6 %']],[215,130,130])
p('Un poste non détaillé séparément en octobre ne peut pas être supposé nul. Le « reste » est calculé d’après les charges énumérées ; Greg indique dans son bilan cumulé qu’il s’agit d’un résultat avant impôts.')
h('La comparaison décisive')
p('<b>CA +28,5 % ; publicité +56,4 % ; résultat calculé +7,0 %.</b> Le supplément de résultat est de 735 € pour 12 174 € de CA supplémentaire, soit environ 6 € conservés pour 100 € de ventes additionnelles entre ces deux bilans. Cette comparaison ne permet pas d’attribuer toute la variation à une cause unique.')
h('Autres bilans et périodes cumulatives')
table([['Période','CA déclaré','Reste'],['Premier mois','20 043 €','Environ 6 470 € annoncés'],['45 jours cumulés','38 700 €','11 960 € recalculés'],['80 jours cumulés','93 839 €','24 385 € recalculés ; environ 24 000 € annoncés']],[125,105,245])
p('Ne pas additionner ces périodes : les bilans cumulés recouvrent des mois déjà présentés. Le premier mois contient des montants transcrits ambigus. Les résultats ne mesurent pas nécessairement tous les coûts économiques, notamment le travail du dirigeant.','small')

page('5 Recherche acquisition et opérations')
h('La recherche produit réellement décrite')
for t in ['Observer les catalogues et offres des concurrents.','Établir une sélection de niches puis éliminer celles dont la concurrence et les marges paraissent défavorables.','Vérifier prix fournisseur et livraison avant de valider un produit.','Évoquer des démarches d’échantillonnage et préparer une boutique soignée.','Lancer, observer les commandes et décider de conserver, modifier ou arrêter.']: bullet(t)
p('Greg raconte notamment une session de quatre heures de recherche, une sélection ramenée à trois niches, puis l’élimination d’une niche trop concurrentielle avec une marge trop serrée. Il ne donne ni algorithme reproductible de détection ni volumes de recherche vérifiables.')
h('Campagnes et variations')
p('Il privilégie une lecture hebdomadaire ou mensuelle. Il rapporte des hausses de budget de 50 à 75 %, des changements de CPC et quelques jours d’adaptation. Ce sont ses observations ; le récit ne prouve pas qu’une baisse vient nécessairement de l’apprentissage publicitaire.')
p('Des journées à zéro sont suivies de rebonds : B passe par exemple d’une journée sans vente à 1 460 € de CA le lendemain. À l’inverse, la répétition de journées vides finit par justifier certains arrêts. Le calendrier d’essai doit rester subordonné au plafond de perte.')
h('Automatisations et tâches restantes')
p('Il teste des relances de panier abandonné sur WhatsApp, rencontre plusieurs applications peu adaptées, puis évoque Coco AI. Il fait aussi réécrire ses e-mails de relance via Fiverr. Aucun gain incrémental mesuré de ces dispositifs n’est fourni.')
p('Il raconte des problèmes de suivi des conversions sur iOS/macOS et conseille de comparer les tableaux de bord. Pour notre outil, les commandes, paiements et remboursements doivent être rapprochés, en conservant séparément l’attribution publicitaire.')
h('Trésorerie et risque de plateforme')
p('Il rapporte des versements différés et des paiements regroupés après le week-end, parfois en dollars alors que les ventes sont en euros. Ces virements sont de la trésorerie reçue, pas un nouveau bénéfice. Ne pas additionner les devises sans conversion sourcée ni transposer ses délais au compte Stripe d’Omar.')
p('Les suspensions et désapprobations montrent une dépendance forte à Google. Les règles actuelles, API et possibilités de publication doivent être vérifiées auprès des plateformes avant intégration ; cette synthèse n’est pas une vérification de leurs conditions actuelles.')

page('6 Qualité des données et limites de transfert')
h('Incohérences à conserver explicitement')
table([['Publication','Chiffres transcrits','Vérification'],['25 septembre 2026','330 € de ventes − 28 € de publicité − 137 € de produits ; résultat annoncé 265 €','Le calcul donne 165 €'],['9 octobre 2026','350 € de ventes − 26 € de publicité − 146 € de produits ; résultat annoncé 277 €','Le calcul donne 178 €'],['Bilan à 80 jours','93 839 − 15 640 − 13 881 − 36 496 − 3 437 ; environ 24 000 € annoncés','Le calcul donne 24 385 €']],[95,265,115])
p('Une divergence peut venir des sous-titres, d’arrondis ou du discours. Sans vérification des pièces ou de la vidéo, il faut préserver la valeur déclarée et le recalcul sans choisir arbitrairement une explication.')
h('Données absentes')
p('Le corpus ne révèle pas les niches, les références exactes et les fournisseurs. Il ne documente pas complètement la livraison, la qualité, les retours, le SAV, les conditions commerciales ou la capacité de réapprovisionnement. Il ne valide ni une niche wellness, ni une stratégie Vinted, ni un modèle d’achat en gros ou de marque propre.')
h('Des paniers élevés plutôt qu’une preuve de grand volume')
p('En septembre, les comptes de commandes rapportés pour B/C/F totalisent environ 95 ventes pour 42 768 € de CA : environ trois commandes par jour et un panier moyen proche de 450 €. La hausse du CA ne démontre donc pas une capacité à traiter un grand nombre de petits articles.')
table([['Dimension','Vinted','E-commerce'],['Produit','État, taille, marque, authenticité','Référence et caractéristiques'],['Approvisionnement','Articles uniques et lots hétérogènes','Réapprovisionnement potentiel'],['Coûts à suivre','Achat, préparation, emballage, temps, incidents','Coût livré, frais, acquisition, retours'],['Capacité de volume','Répétabilité du sourcing et travail physique','Demande, fournisseur, livraison, acquisition']],[95,190,190])
note('<b>Conséquence.</b> Partager un socle de preuves et de calculs, avec des critères distincts pour les deux activités. Les observations de Greg alimentent surtout la branche e-commerce avec acquisition Google ; elles ne suffisent pas à sélectionner une stratégie Vinted ou wellness.')

page('7 Périmètre MVP et brief pour l’agent')
p('Proposition de périmètre, à valider avant implémentation : commencer par découverte, évaluation et suivi des essais. Un coût essentiel inconnu doit produire le statut « à documenter », jamais une marge artificiellement favorable.')
table([['Module initial','Résultat attendu'],['Dossier d’opportunité','Produit, pays, canal, prix observés, dates et sources'],['Comparaison fournisseur','Référence exacte, coût livré, minimum de commande, délai, disponibilité'],['Économie par commande','Recette nette de taxes, coûts variables, provision incidents, contribution et CPA cible'],['Suivi d’essai','Dépenses, commandes, remboursements, trésorerie, plafond de perte et décision'],['Classement explicable','Demande observée, rentabilité potentielle, fiabilité des données, capital et sourcing répétable']],[150,325])
h('Calcul à intégrer')
p('<b>Contribution avant acquisition = recette nette de taxes − produit livré − autres frais variables − provision incidents.</b> Le CPA cible maximal retire ensuite la contribution souhaitée. Les charges fixes, impôts et travail doivent rester identifiés dans l’analyse globale ; éviter le double comptage.')
p('<b>Exemple fictif existant :</b> 250 − 130 − 10 − 10 = 100 € avant publicité. Pour conserver 40 €, CPA cible maximal de 60 €. À une conversion hypothétique de 1 %, CPC maximal de 0,60 €. Ces hypothèses ne prédisent ni la demande ni les ventes.')
h('Ordre de travail proposé')
p('Comparer les opportunités des deux activités, vérifier la demande et l’approvisionnement, puis choisir un premier essai borné. Avec 500 € au total, conserver une réserve et éviter de financer cinq boutiques en parallèle. Aucune répartition budgétaire précise ni dépense n’est validée ici.')
p('Automatiser ensuite les tâches répétitives mesurables, lorsque les accès sont confirmés. Les achats automatiques, la publication et les modèles prédictifs viennent après la validation des opérations et la collecte de ventes fiables. Le choix de stack reste provisoire ; ce document n’autorise pas une migration de l’application existante.')
note('<b>Brief à transmettre.</b> Construire un outil qui explique pourquoi une opportunité mérite un test, combien ce test peut coûter et ce qu’il rapporte réellement. Conserver les inconnues, recalculer les marges et séparer résultat et trésorerie. La première validation recherchée est une offre que nous pouvons approvisionner, vendre, livrer et répéter avec une contribution positive mesurée. Priorité wellness pour l’e-commerce ; évaluation distincte de l’état, du temps de travail et de la répétabilité du sourcing pour Vinted.')

page('8 Sources et points de contrôle')
p('Source principale : greg_ecom_transcriptions.md, compilation locale de 116 vidéos. Les liens suivants permettent de retrouver les épisodes structurants. Les dates ci-dessous sont celles de publication. Les pages sources n’ont pas fait l’objet d’une nouvelle vérification web pour produire ce PDF.')
refs=[('19 juillet 2025 — Modèle et objectif initial','7528857216007326998'),('6 août 2025 — Retrait du produit à 500 €','7535527607740288278'),('9 décembre 2025 — Suspension et redémarrage','7581902481832152342'),('13 août 2026 — Bilan historique revendiqué','7673541712840510753'),('17 août 2026 — Premier état des cinq boutiques','7674948190243802400'),('1 septembre 2026 — Premier bilan mensuel','7680612323530165536'),('14 septembre 2026 — Bilan des 45 jours','7685426070203518241'),('23 septembre 2026 — Première vente de F','7688747621728390432'),('2 octobre 2026 — Bilan de septembre','7692091573147880737'),('19 octobre 2026 — Bilan des 80 jours','7698415961438801184'),('5 novembre 2026 — Bilan d’octobre','7704721768354794785'),('8 novembre 2026 — Dernier état de G et H','7705841628153531680')]
for label,vid in refs:
    url='https://www.tiktok.com/@greg.ecom/video/'+vid
    p('<b>'+label+'</b><br/><link href="'+url+'" color="#195E8A">'+url+'</link>','small')
h('Contrôles avant toute décision commerciale')
p('Rechercher des preuves propres au candidat : demande sur le pays cible, prix réellement comparables, coût livré et conditions du fournisseur, possibilité de réapprovisionnement, coûts du canal, trésorerie et résultats de ventes livrées. Vérifier les règles/API actuelles de la plateforme choisie. Ne pas déduire le régime fiscal d’Omar de son SIRET/SIREN ou de Stripe.')
p('Le guide PDF historique est conservé. Cette synthèse corrige notamment son affirmation de quatre échecs définitifs sur huit et sa présentation trop certaine du budget publicitaire par boutique. Elle ne modifie aucun résultat historique ni les transcriptions.','small')

def footer(canvas,doc):
    canvas.saveState();canvas.setStrokeColor(colors.HexColor('#DCE4EB'));canvas.line(50,43,A4[0]-50,43);canvas.setFont('DV',7);canvas.setFillColor(GRAY);canvas.drawString(50,30,'Greg Ecom • Synthèse pour agent • 02/12/2026');canvas.drawRightString(A4[0]-50,30,str(doc.page));canvas.restoreState()
doc=SimpleDocTemplate(str(OUT),pagesize=A4,rightMargin=60,leftMargin=60,topMargin=49,bottomMargin=58,title='Greg Ecom — Chiffres essais et leçons pour le projet Vinted et e-commerce',author='Synthèse de projet pour Omar')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(OUT)
from pypdf import PdfReader
reader=PdfReader(OUT)
print('Pages:',len(reader.pages),'Bytes:',OUT.stat().st_size)
for i,pg in enumerate(reader.pages,1):
    txt=pg.extract_text()
    print(i,len(txt),txt[:85].replace('\n',' | '))
assert len(reader.pages)==9, 'Unexpected overflow: inspect page breaks'
assert all(len(pg.extract_text())>300 for pg in reader.pages)
assert '11 302' in ''.join(pg.extract_text() for pg in reader.pages)
