from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ACCENT = colors.HexColor("#E8551E"); INK = colors.HexColor("#1F2328"); MUTED = colors.HexColor("#5B6470")
SOFT = colors.HexColor("#FFF1EA"); LINE = colors.HexColor("#E4E1DC")
base = getSampleStyleSheet()
S = {
    "title": ParagraphStyle("t", parent=base["Title"], fontName="Helvetica-Bold", fontSize=26, leading=31, textColor=INK, alignment=TA_LEFT, spaceAfter=8),
    "sub": ParagraphStyle("s", fontName="Helvetica", fontSize=12.5, leading=18, textColor=MUTED, spaceAfter=18),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17, leading=22, textColor=INK, spaceBefore=16, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12.5, leading=17, textColor=ACCENT, spaceBefore=10, spaceAfter=4),
    "p": ParagraphStyle("p", fontName="Helvetica", fontSize=10.5, leading=15.5, textColor=INK, spaceAfter=6),
    "small": ParagraphStyle("sm", fontName="Helvetica", fontSize=9, leading=13, textColor=MUTED, spaceAfter=4),
    "box": ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=15.5, textColor=INK),
    "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=9.5, leading=13, textColor=INK),
    "cellb": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=9.5, leading=13, textColor=INK),
}
import re
NB = lambda t: re.sub(r"(\d) (?=\d)", "\\1\u00a0", re.sub(r"(\d) (€|%)", "\\1\u00a0\\2", t))
P = lambda t, s="p": Paragraph(NB(t), S[s])

def bullets(items):
    return ListFlowable([ListItem(P(i), leftIndent=12, bulletColor=ACCENT) for i in items], bulletType="bullet", start="•", leftIndent=12, bulletFontSize=9)

def numbered(items):
    return ListFlowable([ListItem(P(i), leftIndent=14) for i in items], bulletType="1", leftIndent=14, bulletFontName="Helvetica-Bold", bulletColor=ACCENT)

def box(text, fill=SOFT, edge=ACCENT):
    t = Table([[Paragraph(text, S["box"])]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), fill), ("LINEBEFORE", (0, 0), (0, -1), 3, edge),
                           ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                           ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    return KeepTogether([t, Spacer(1, 10)])

def table(rows, widths, bold_last=False):
    data = [[Paragraph(NB(c), S["cellb"] if r == 0 or (bold_last and r == len(rows) - 1) else S["cell"]) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    return KeepTogether([t, Spacer(1, 10)])

def footer(canvas, doc):
    canvas.saveState(); canvas.setFont("Helvetica", 8); canvas.setFillColor(MUTED)
    canvas.drawString(2.3 * cm, 1.2 * cm, "Guide de démarrage e-commerce Google Ads, d'après les vidéos de @greg.ecom")
    canvas.drawRightString(A4[0] - 2.3 * cm, 1.2 * cm, f"{doc.page}"); canvas.restoreState()

story = []
story += [Spacer(1, 1.2 * cm), P("Lancer sa boutique avec Google Ads", "title"),
          P("Guide de démarrage pour débutant, tiré des 116 vidéos TikTok de @greg.ecom (juillet 2025 à novembre 2026) : sa méthode, ses chiffres, ses erreurs, et une feuille de route pour tes premières semaines.", "sub"),
          box("<b>À lire avant tout.</b> Ce guide résume ce qu'un vendeur raconte sur TikTok. Ses chiffres ne sont pas vérifiés, "
              "ils viennent de sous-titres automatiques (quelques erreurs possibles), et il montre surtout ce qui a marché pour lui. "
              "Lui-même a vu 4 boutiques sur 8 échouer et ses comptes Google suspendus plusieurs fois. Ce n'est pas un conseil financier : "
              "ne mets que de l'argent que tu peux perdre.", colors.HexColor("#F4F2EE"), MUTED)]

story += [P("1. Le modèle en une page", "h1"),
          P("Greg vend des produits <b>chers</b> (souvent 300 à 1 100 €) sur des boutiques Shopify, en dropshipping : le fournisseur expédie, il ne gère pas de stock. "
            "Sa seule source de clients est <b>Google Ads</b>, surtout les annonces Google Shopping, qui touchent des gens qui cherchent déjà le produit."),
          table([["Choix", "Ce qu'il fait", "Pourquoi"],
                 ["Produit", "Au moins 100 €, plutôt 300 à 1 100 €, avec 35 à 50 % de marge", "Une seule vente couvre la pub de plusieurs jours"],
                 ["Boutique", "Marque blanche (« white label »), page produit très soignée", "Inspirer confiance pour un achat cher"],
                 ["Trafic", "Google Ads uniquement, une campagne bien réglée", "Pas besoin de produire des dizaines de vidéos pub"],
                 ["Rythme", "Plusieurs boutiques testées en parallèle", "On garde celles qui vendent, on coupe les autres"]],
                [3 * cm, 7.2 * cm, 6.2 * cm]),
          P("Ses résultats annoncés : environ 180 000 € de ventes en 9 mois sur une boutique (environ 35 % de marge, soit environ 63 000 € net selon lui), "
            "puis 42 768 € de ventes en septembre 2026 et 54 942 € en octobre 2026 sur plusieurs boutiques.", "small")]

story += [P("2. Ce qu'il te faut avant de commencer", "h1"),
          bullets(["<b>Un budget pub de test</b> : il met environ 50 € par jour et par boutique. Sur ses tests, il a fallu 1 000 à 1 400 € de pub en 2 semaines "
                   "pour savoir si une boutique tenait. Prévois de pouvoir perdre ce budget.",
                   "<b>De la trésorerie</b> : il paie la pub et les produits avant d'être payé. Shopify lui verse l'argent par lots, par exemple celui du week-end le lundi.",
                   "<b>Une structure légale</b> : il déduit la TVA de ses ventes, donc il vend avec une entreprise. Renseigne-toi sur ton statut et la TVA avant de lancer.",
                   "<b>Un compte Shopify, un compte Google Ads et Google Merchant Center</b> (le catalogue de produits que Google affiche).",
                   "<b>De la patience</b> : ses boutiques ont mis entre 5 et 18 jours à faire leur première vente."])]

story += [P("3. Les étapes, dans l'ordre", "h1"),
          P("Étape 1 · Trouver le produit", "h2"),
          bullets(["Espionne ce qui se vend chez les concurrents de ta niche. Pour lui, « ce n'est pas copier, c'est comprendre son marché et l'adapter ».",
                   "Fais une liste courte de 2 ou 3 niches, puis élimine celles où la concurrence est trop serrée.",
                   "Commande des échantillons pour vérifier la qualité avant de vendre.",
                   "Choisis un produit cher avec une vraie marge : il vise 35 à 50 %."]),
          P("Étape 2 · Monter la boutique", "h2"),
          bullets(["Soigne la page produit : visuels, éléments de réassurance (livraison, retours, garanties). Selon lui, c'est ce qui a fait passer un produit de 0 à 3 ventes par jour.",
                   "Respecte les règles de Google Merchant Center : il s'est fait refuser son meilleur produit et suspendre son compte. Une boutique bloquée ne vend plus du tout.",
                   "Ses 3 piliers : <b>un bon produit, un bon site, une bonne offre</b>."]),
          P("Étape 3 · Lancer la pub", "h2"),
          bullets(["Une campagne Google Shopping, environ 50 € par jour et par boutique.",
                   "Les premiers jours coûtent sans rapporter : Google « teste » et cherche qui achète. C'est normal, ne coupe pas trop vite.",
                   "Google ne dépense pas toujours tout ton budget : la dépense suit les clics et la demande."]),
          P("Étape 4 · Récupérer les ventes perdues", "h2"),
          bullets(["Relance les paniers abandonnés : il le fait par e-mail et par WhatsApp (application Coco AI).",
                   "Il a fait réécrire ses e-mails de relance par un prestataire Fiverr, car les anciens ne vendaient pas assez."]),
          P("Étape 5 · Décider : garder, augmenter ou couper", "h2"),
          bullets(["Juge sur une semaine ou un mois, <b>jamais sur une journée</b>. Une boutique peut faire 0 un jour et 1 000 € le lendemain.",
                   "Donne environ <b>3 semaines</b> à une nouvelle boutique, puis coupe si elle n'est pas rentable (lui a coupé après 2 ventes en 3 semaines).",
                   "Pour augmenter, il monte le budget de 50 à 75 % d'un coup, puis laisse 4 à 5 jours de rodage où les résultats baissent souvent.",
                   "Ajoute des produits à une boutique qui marche pour qu'elle tienne même si le produit vedette disparaît."])]

story += [PageBreak(), P("4. Savoir ce qu'il te reste vraiment", "h1"),
          P("Le chiffre d'affaires ne veut rien dire tout seul. Fais ce calcul tous les jours, comme lui :"),
          box("<b>Bénéfice = ventes - coût des produits - pub - frais - TVA</b>"),
          P("Exemple d'une journée (boutique B, 18 août 2026) :", "h2"),
          table([["Poste", "Montant"], ["Ventes", "940 €"], ["Coût des produits", "- 313 €"], ["Pub Google", "- 36 €"], ["Bénéfice affiché", "591 €"]],
                [10 * cm, 6.4 * cm], bold_last=True),
          P("Exemple d'un mois entier (octobre 2026, toutes boutiques) :", "h2"),
          table([["Poste", "Montant"], ["Ventes", "54 942 €"], ["TVA", "- 9 157 €"], ["Pub Google", "- 9 871 €"],
                 ["Coût des produits", "- 22 883 €"], ["Frais", "- 1 729 €"], ["Reste, selon lui", "environ 11 000 €, soit 20 % des ventes"]],
                [10 * cm, 6.4 * cm], bold_last=True),
          box("<b>Sa propre leçon :</b> en octobre il a vendu 28 % de plus qu'en septembre, mais n'a gagné qu'environ 7 % de plus. "
              "Sur chaque 100 € de ventes en plus, il ne lui restait qu'environ 6 €. Vendre plus ne suffit pas : surveille la marge.")]

story += [KeepTogether([P("5. Les pièges qu'il a rencontrés", "h1"),
          table([["Piège", "Ce qui s'est passé", "Comment s'en protéger"],
                 ["Compte Google bloqué", "Compte Google Ads fermé fin 2025 : il dit avoir « tout perdu » et a dû relancer une autre boutique", "Respecter les règles Google, ne pas dépendre d'une seule boutique ou d'un seul compte"],
                 ["Merchant Center suspendu", "Suspendu avant même de lancer la pub sur une nouvelle boutique", "Vérifier pages légales, infos produit et livraison avant de soumettre"],
                 ["Produit refusé", "Son produit à 500 € qui faisait l'essentiel des ventes a été désapprouvé", "Avoir plusieurs produits qui vendent"],
                 ["Mauvais suivi des ventes", "Shopify suit mal les ventes sur iPhone et Mac", "Vérifier les conversions directement dans Google Ads"],
                 ["Boutiques qui ne décollent pas", "4 boutiques sur 8 abandonnées (de -48 € à -285 € chacune)", "Fixer une date limite et un budget maximum avant de lancer"],
                 ["Arnaques", "Un faux compte TikTok à son nom proposait des paiements en crypto", "Ne jamais payer quelqu'un qui te contacte en privé avec une « méthode »"]],
                [3.6 * cm, 6.6 * cm, 6.2 * cm])])]

story += [P("6. Ta feuille de route pour les 30 premiers jours", "h1"),
          table([["Quand", "À faire"],
                 ["Semaine 1", "Choisir ta structure légale et comprendre la TVA. Fixer ton budget maximum de perte. Chercher 2 ou 3 niches, commander des échantillons."],
                 ["Semaine 2", "Monter la boutique et soigner la page produit. Vérifier les règles Google Merchant Center. Préparer les relances de paniers abandonnés."],
                 ["Semaine 3", "Lancer la campagne à environ 50 € par jour. Noter chaque jour : ventes, pub, coût produit, bénéfice. Ne rien couper avant 7 jours."],
                 ["Semaine 4", "Faire le bilan sur la semaine : rentable, on garde et on améliore ; pas de vente ou à perte, on fixe une date limite et on prépare un autre produit."]],
                [3 * cm, 13.4 * cm]),
          P("7. Ses règles, en résumé", "h1"),
          numbered(["Un produit cher avec une vraie marge, pas un gadget à 20 €.",
                    "Une page produit qui rassure vaut mieux qu'un budget pub plus gros.",
                    "Laisser Google apprendre : ne pas paniquer pendant les premiers jours.",
                    "Juger sur la semaine ou le mois, jamais sur une journée.",
                    "Couper sans regret ce qui ne marche pas après environ 3 semaines.",
                    "Calculer le bénéfice réel tous les jours, TVA comprise.",
                    "Ne pas dépendre d'un seul produit, d'une seule boutique ou d'un seul compte."]),
          Spacer(1, 10),
          P("Petit lexique", "h2"),
          table([["Mot", "Sens"],
                 ["Dropshipping", "Tu vends, le fournisseur expédie directement au client"],
                 ["Google Shopping", "Annonces Google avec photo et prix du produit"],
                 ["Merchant Center", "Outil Google où tu déposes ton catalogue de produits"],
                 ["CPC", "Coût par clic : ce que tu paies quand quelqu'un clique sur ton annonce"],
                 ["Taux de conversion", "Part des visiteurs qui achètent"],
                 ["Panier abandonné", "Client qui a mis un produit au panier sans payer"],
                 ["Scale", "Augmenter le budget d'une boutique qui marche"]],
                [4.2 * cm, 12.2 * cm]),
          P("Source : sous-titres automatiques des 116 vidéos publiques de @greg.ecom sur TikTok, résumés le 9 novembre 2026 pour un usage personnel. "
            "Les montants peuvent contenir des erreurs de transcription : vérifie sur la vidéo d'origine avant de t'y fier.", "small")]

doc = SimpleDocTemplate("Guide_debutant_ecommerce_Google_Ads.pdf", pagesize=A4, leftMargin=2.3 * cm, rightMargin=2.3 * cm,
                        topMargin=2 * cm, bottomMargin=2 * cm, title="Lancer sa boutique avec Google Ads", author="Résumé des vidéos de @greg.ecom")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("ok")
