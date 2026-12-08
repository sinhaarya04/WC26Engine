#!/usr/bin/env python3
"""
Research Overrides — manual score overrides based on deep research of all 48 teams.

Combines ELO-Poisson baseline with qualitative factors:
  - Opening match nerves (favorites drop points in MD1)
  - Historical upsets and head-to-head patterns
  - Current form / squad quality adjustments
  - Blowout potential for massive mismatches
  - Tournament pedigree and tactical matchup analysis

Each override includes a rationale.
"""

# Format: match_id -> (home_score, away_score, rationale)
OVERRIDES = {
    # ══════════════════════════════════════════════════════
    # GROUP A: Mexico, South Africa, South Korea, Czechia
    # ══════════════════════════════════════════════════════
    # MD1
    1: (1, 1, "Opening match nerves for co-host Mexico. 2010 WC echo (Mexico 1-1 SA). Ronwen Williams is elite GK. SA's defensive setup under Broos frustrates Mexico early."),
    2: (2, 1, "South Korea's Son/Kim/Lee trio too strong. Korea historically start WCs well. Czechia organized but lack cutting edge."),
    # MD2
    25: (1, 0, "Czechia's Schick threat but SA dig in. Low-quality affair, Czechia nick it."),
    28: (2, 0, "Mexico settle after MD1 scare. Azteca-like atmosphere. Son contained; Mexico dominate."),
    # MD3
    53: (1, 1, "Dead rubber. Both teams already know their fate. Low intensity draw."),
    54: (0, 2, "Mexico cruise. Czechia already deflated. Lozano/Alvarez seal it."),

    # ══════════════════════════════════════════════════════
    # GROUP B: Canada, Bosnia, Qatar, Switzerland
    # ══════════════════════════════════════════════════════
    # MD1
    3: (1, 1, "Co-host nerves for Canada. Bosnia physical & organized. Dzeko hold-up causes problems. Davies brilliant but Canada lack composure."),
    5: (0, 2, "Switzerland too strong. Xhaka controls midfield. Qatar's domestic-only squad exposed. Qatar worst WC host record continues."),
    # MD2
    26: (2, 0, "Switzerland clinical. Bosnia can't live with Xhaka-Akanji axis."),
    27: (2, 0, "Canada bounce back at home. Jonathan David brace. Qatar outclassed."),
    # MD3
    49: (1, 1, "Group decider. Tight, tense. Canada's home crowd roars but Switzerland's tournament experience shows. Neither can break through."),
    50: (1, 0, "Bosnia beat Qatar. Demirovic goal. Qatar finish pointless again."),

    # ══════════════════════════════════════════════════════
    # GROUP C: Brazil, Morocco, Haiti, Scotland
    # ══════════════════════════════════════════════════════
    # MD1 — Rodrygo OUT (ACL), Estêvão OUT, Neymar doubtful. Brazil significantly weakened.
    6: (0, 0, "HEADLINE UPSET. Brazil without Rodrygo & Estêvão, Neymar doubtful. Morocco's 2022 WC semi defense holds. Hakimi vs Vini Jr. Ancelotti's first WC match cautious. 0-0 stalemate."),
    7: (0, 2, "Scotland too organized for Haiti. McTominay & McGinn control. Haiti spirited but outclassed."),
    # MD2
    30: (0, 1, "Morocco grind past Scotland. Hakimi assist, En-Nesyri goal. Clarke's 5-4-1 almost holds but Morocco quality tells."),
    31: (3, 0, "Brazil find form vs Haiti. Vinicius Jr + Endrick. But without Rodrygo, slightly less devastating than full strength."),
    # MD3
    51: (3, 0, "Morocco cruise. Haiti outclassed. Ziyech masterclass."),
    52: (0, 2, "Brazil win but Scotland make it hard. Vinicius + Raphinha goals. No Rodrygo limits Brazil's depth."),

    # ══════════════════════════════════════════════════════
    # GROUP D: USA, Paraguay, Australia, Türkiye
    # ══════════════════════════════════════════════════════
    # MD1
    4: (2, 0, "Co-host USA dominant. Pulisic-Reyna-Weah attack overwhelms Paraguay. Home crowd lifts them. Paraguay defensive but broken down."),
    8: (0, 1, "Türkiye's golden generation (Yildiz, Guler, Calhanoglu) too sharp. Australia competitive but Türkiye's technical quality wins."),
    # MD2
    29: (2, 1, "USA survive a scare. Australia's physicality causes problems but McKennie late winner."),
    32: (2, 1, "Türkiye edge Paraguay. Calhanoglu free kick. Tight game, Türkiye's class shows."),
    # MD3
    59: (1, 1, "Dead rubber feel. Both already through. Türkiye rest players. USA coast. Draw suits both."),
    60: (1, 0, "Paraguay desperate but Australia hold on. Neither advances. Drab affair."),

    # ══════════════════════════════════════════════════════
    # GROUP E: Germany, Curaçao, Ivory Coast, Ecuador
    # ══════════════════════════════════════════════════════
    # MD1
    9: (4, 0, "Germany demolish debutants. Musiala, Wirtz, Havertz run riot. Model undersells blowout."),
    11: (1, 1, "UPSET DRAW. Ivory Coast's AFCON pedigree (2023 champs). Haller/Kessie vs Ecuador's organized press. Tight, cagey."),
    # MD2
    34: (2, 0, "Germany professional. Ivory Coast compete but Musiala-Wirtz too creative."),
    35: (3, 0, "Ecuador dispatch Curaçao. Valencia-like clinical finishing."),
    # MD3
    55: (0, 3, "Ivory Coast destroy Curaçao. Haller hat trick. Dead rubber for AFCON champs to express themselves."),
    56: (1, 1, "UPSET. Ecuador hold Germany. Dead rubber for Germany (already through). Ecuador's CONMEBOL grit."),

    # ══════════════════════════════════════════════════════
    # GROUP F: Netherlands, Japan, Sweden, Tunisia
    # ══════════════════════════════════════════════════════
    # MD1
    10: (1, 1, "UPSET DRAW. Netherlands without Timber AND de Ligt — defense gutted. Japan's 2022 WC giant-killing form. Mitoma/Kubo exploit Dutch defensive gaps."),
    12: (1, 0, "Sweden edge Tunisia. Tight, tactical. Isak the difference."),
    # MD2
    33: (2, 0, "Netherlands respond. Gakpo-Simons too much for Sweden. Koeman's team dominant."),
    36: (0, 2, "Japan beat Tunisia comfortably. Kubo-Mitoma-Doan overwhelming speed."),
    # MD3
    57: (0, 2, "Netherlands clinch group. Tunisia outclassed."),
    58: (2, 1, "Japan beat Sweden. Finish 2nd on 7pts. Japan's WC stock continues to rise."),

    # ══════════════════════════════════════════════════════
    # GROUP G: Belgium, Egypt, Iran, New Zealand
    # ══════════════════════════════════════════════════════
    # MD1
    14: (1, 1, "UPSET DRAW. Belgium's slow WC starts (drew Canada 2022, lost to Morocco). Salah counter-attack. Egypt's defensive discipline holds."),
    16: (2, 0, "Iran comfortable. Taremi brace. NZ outmatched. Iran's WC experience shows."),
    # MD2
    38: (2, 1, "Belgium recover. De Bruyne (if fit) unlocks Iran. But Iran score on counter — they always do."),
    40: (0, 2, "Egypt beat NZ. Salah goal + Marmoush. Professional."),
    # MD3
    65: (0, 3, "Belgium cruise vs NZ. Dead rubber. Doku, Openda shine."),
    66: (1, 1, "Egypt vs Iran — the 2nd place decider. Both defensive. Set piece chaos. 1-1 the likeliest result."),

    # ══════════════════════════════════════════════════════
    # GROUP H: Spain, Cape Verde, Saudi Arabia, Uruguay
    # ══════════════════════════════════════════════════════
    # MD1
    13: (3, 0, "Spain demolish debutants. Yamal + Nico Williams destroy CV. Model undersells blowout (7-0 vs Saudi in 2022)."),
    15: (0, 1, "Uruguay's Nunez-Valverde axis too strong. Saudi can't replicate 2022 Argentina magic vs Bielsa's pressing trap."),
    # MD2
    37: (2, 0, "Spain cruise again. Saudi Arabia outclassed."),
    39: (2, 0, "Uruguay professional. Cape Verde brave but quality gap too big."),
    # MD3
    63: (1, 1, "Battle of the underdogs. Both already eliminated. Cape Verde earn a historic WC point."),
    64: (1, 1, "UPSET DRAW. Uruguay push Spain but both already through. Bielsa rests key players. Dead rubber."),

    # ══════════════════════════════════════════════════════
    # GROUP I: France, Senegal, Iraq, Norway
    # ══════════════════════════════════════════════════════
    # MD1
    17: (1, 1, "HEADLINE UPSET. Mbappe doubtful/limited. 2002 echo — Senegal beat France in opener. Without full-fit Mbappe, France blunted. Senegal's pace + physicality earns a point."),
    18: (0, 2, "Norway stronger than expected (35-1 tournament odds). Haaland fully fit, Odegaard sharp. Iraq emotional but outclassed. Haaland brace."),
    # MD2
    42: (2, 0, "France recover vs Iraq. Mbappe returns (if fit) or Dembele/Thuram step up. France's depth still overwhelming."),
    43: (0, 1, "Senegal edge Norway. Pace on the counter. Haaland anonymous. Pape Sarr controls midfield."),
    # MD3
    61: (1, 2, "Haaland finally scores! Brace. But France already through, rest Mbappe. Norway get a consolation win."),
    62: (2, 0, "Senegal seal 2nd. Professional vs Iraq. AFCON quality shows."),

    # ══════════════════════════════════════════════════════
    # GROUP J: Argentina, Algeria, Austria, Jordan
    # ══════════════════════════════════════════════════════
    # MD1
    19: (1, 0, "Tighter than model suggests. Algeria sit deep (2014 WC template). Argentina patient. Late Alvarez winner."),
    20: (2, 0, "Austria's Rangnick press overwhelms debutants. Sabitzer + Baumgartner. Jordan's Asian Cup run doesn't translate here."),
    # MD2
    41: (2, 0, "Argentina too strong. Alvarez + Messi (sub) goals. Austria compete but gap is real."),
    44: (1, 1, "UPSET DRAW. Jordan's compact defense frustrates Algeria. Historic WC point for Jordan."),
    # MD3
    71: (1, 1, "Dead rubber. Algeria and Austria both know their fate. Draw."),
    72: (0, 3, "Argentina unleash on Jordan. Messi farewell group-stage? Garnacho + Nico Paz goals."),

    # ══════════════════════════════════════════════════════
    # GROUP K: Portugal, DR Congo, Uzbekistan, Colombia
    # ══════════════════════════════════════════════════════
    # MD1
    21: (3, 0, "Portugal demolish DR Congo. Ronaldo (41) starts, scores from pen. Leao + Bernardo complete rout."),
    24: (0, 2, "Colombia's Copa 2024 form continues. Diaz + Arias destroy Uzbekistan. Clinical."),
    # MD2
    45: (2, 0, "Portugal ease past debutants. Vitinha masterclass."),
    48: (2, 0, "Colombia professional. DR Congo physical but outclassed technically."),
    # MD3
    69: (2, 1, "UPSET. Colombia beat Portugal! Diaz counter-attack. Copa 2024 finalists announce themselves. Colombia top the group."),
    70: (1, 0, "DR Congo edge Uzbekistan. AFCON semifinalists' quality shows. Wissa goal."),

    # ══════════════════════════════════════════════════════
    # GROUP L: England, Croatia, Ghana, Panama
    # ══════════════════════════════════════════════════════
    # MD1
    22: (1, 1, "UPSET DRAW. England's slow tournament starts (1-1 USA 2022, 0-0 Scotland Euro 2020). Croatia's 2018 WC semifinal ghost. Kovacic-Modric midfield holds."),
    23: (1, 1, "Scrappy draw. Ghana's Kudus brilliance vs Panama's organization. Neither can find a winner."),
    # MD2
    46: (2, 0, "England wake up. Bellingham + Saka destroy Ghana. Tuchel's adjustments work."),
    47: (0, 1, "Croatia edge Panama. Tight game. Croatia's tournament DNA. Late Kramaric winner."),
    # MD3
    67: (0, 2, "England cruise. Panama outmatched. Foden + Palmer."),
    68: (2, 0, "Croatia beat Ghana. Gvardiol dominant. Croatia secure 2nd."),
}
