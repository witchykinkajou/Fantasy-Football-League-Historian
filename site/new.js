// What's new on the site, newest first. Add an entry when league members would notice the change, and leave out fixes.
//   id      never change it: each visitor's browser remembers the ones it has seen
//   to      the page it's on, then the heading it's under, like season/points-race. The entry only shows if that page does.
//   opens   instead of "to", the id of a button that opens it
//   card    the few words on the card that announces it
//   when    leaves the entry out of leagues it doesn't apply to. now is the latest season in stats.json.
//   pic     a small drawing, 240 by 140. people are four managers' colors, and the rest follows the visitor's theme.
window.NEW = [
  { id: 'winnings', on: '2026-12-30', to: 'winnings', card: 'See who’s won the most money', title: 'Winnings',
    text: 'What everyone has won since the league started, and who got paid each season.',
    pic: people => [112, 76, 48].map((h, i) => `<rect class="mc" style="--c:${people[i]}" x="${28 + i * 66}" y="${126 - h}" width="52" height="${h}" rx="8" fill="var(--line)"/><circle cx="${54 + i * 66}" cy="${148 - h}" r="11" fill="var(--hot)"/>`).join('') },
  { id: 'order', on: '2026-12-30', to: 'season/next-draft-order', when: now => !!now.draft, card: 'See who’s picking first', title: 'Next draft order',
    text: 'Who would pick where in the next draft, by the league’s own rules. It moves with every week’s scores.',
    pic: people => people.map((c, i) => `<text x="24" y="${34 + i * 29}" font-size="18" font-weight="800" fill="var(--soft)">${i + 1}</text><rect class="mc" style="--c:${c}" x="50" y="${18 + i * 29}" width="20" height="20" rx="6" fill="var(--line)"/><rect x="82" y="${22 + i * 29}" width="${[126, 98, 112, 74][i]}" height="12" rx="6" fill="var(--${i ? 'dim' : 'hot'})"/>`).join('') },
  { id: 'consolation', on: '2026-12-30', to: 'season/consolation-bracket', when: now => !!now.consol && !!(now.consol.seeds.length || now.consol.games.length || now.consol.winner), card: 'Follow the consolation bracket', title: 'Consolation bracket',
    text: 'The teams that missed the playoffs still have something to play for. See the games, and every past winner on the Playoffs page.',
    pic: people => `<path d="M76 32H112V70H148M76 108H112V70" fill="none" stroke="var(--dim)" stroke-width="4"/>${[[24, 18], [24, 94], [152, 56]].map(([x, y], i) => `<rect class="mc" style="--c:${people[i % 2]}" x="${x}" y="${y}" width="56" height="28" rx="9" fill="var(--line)"/>`).join('')}` },
  { id: 'rookies', on: '2026-12-30', to: 'draft', when: now => now.valued, card: 'See who drafts rookies best', title: 'Rookie draft grades',
    text: 'The draft room now looks only at rookie drafts, and grades every pick by what the player is worth today.',
    pic: people => [[150, 34], [96, 104], [120, 62]].map(([a, b], i) => `<g class="mc" style="--c:${people[i]}"><path d="M40 ${a > b ? 112 - i * 8 : 28 + i * 8}L200 ${b}" stroke="var(--line)" stroke-width="5" stroke-linecap="round"/><circle cx="40" cy="${a > b ? 112 - i * 8 : 28 + i * 8}" r="8" fill="var(--line)"/><circle cx="200" cy="${b}" r="11" fill="var(--line)"/></g>`).join('') },
  { id: 'elo', on: '2026-12-29', to: 'elo', card: 'See who’s rated No. 1', title: 'Elo ratings',
    text: 'One number for how strong each manager is, moved by every week they play. See who was on top and for how long. Season pages have power rankings to match.',
    pic: people => `<path d="M16 58H224" stroke="var(--dim)" stroke-dasharray="3 5"/><path d="M16 74L48 82 80 70 112 88 144 80 176 96 224 90M16 46L48 60 80 52 112 44 144 62 176 56 224 68" fill="none" stroke="var(--dim)" stroke-width="2.5"/>
      <path class="mc" style="--c:${people[0]}" d="M16 84L48 66 80 78 112 50 144 40 176 44 224 22" fill="none" stroke="var(--line)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
      ${[[1, 16, 60], [2, 76, 40], [0, 116, 108]].map(([i, x, w]) => `<rect class="mc" style="--c:${people[i]}" x="${x}" y="114" width="${w}" height="12" fill="var(--line)"/>`).join('')}` },
  { id: 'race', on: '2026-12-29', to: 'season/points-race', card: 'Watch the points race', title: 'Points race',
    text: 'Press play and watch everyone’s points add up week by week, with every lead change on the way. Past seasons have one too.',
    pic: people => people.map((c, i) => `<g class="mc" style="--c:${c}"><path d="M16 ${26 + i * 29}H${196 - i * 34}" stroke="var(--line)" stroke-width="10" stroke-linecap="round" opacity=".3"/><circle cx="${204 - i * 34}" cy="${26 + i * 29}" r="12" fill="var(--line)"/></g>`).join('') },
  { id: 'bench', on: '2026-12-29', to: 'season/management', card: 'See who left points on the bench', title: 'Points left on the bench',
    text: 'How close each manager came to their best lineup, their worst week for it, and what it cost them.',
    pic: () => [150, 128, 142, 96].map((w, i) => `<rect x="16" y="${18 + i * 29}" width="${w}" height="16" rx="5" fill="var(--bar)"/><rect x="${w + 20}" y="${18 + i * 29}" width="${[22, 48, 30, 84][i]}" height="16" rx="5" fill="var(--hot)"/>`).join('') },
  { id: 'themes', on: '2026-12-28', opens: 'palette', card: 'Pick your own theme', title: 'Themes',
    text: 'Eight looks for the site, each in light and dark. Only you see the one you pick.',
    pic: () => ['catppuccin', 'everforest', 'tokyo-night'].map((k, i) => `<g data-look="${k}" transform="translate(${16 + i * 72} 24)"><rect width="64" height="92" rx="10" fill="var(--side)"/><rect x="16" y="5" width="43" height="82" rx="6" fill="var(--bg)"/><rect x="22" y="14" width="26" height="6" rx="3" fill="var(--ink)"/><rect x="22" y="27" width="30" height="6" rx="3" fill="var(--bar)"/><rect x="22" y="40" width="18" height="6" rx="3" fill="var(--hot)"/></g>`).join('') },
  { id: 'house', on: '2026-12-28', to: 'season/house-rule-points', when: now => now.extra.length > 0, card: 'See every house rule bonus', title: 'House rule points',
    text: 'The points your league adds by its own rules are in the scores, and each one is listed. Look for the plus beside a score.',
    pic: people => `<rect class="mc" style="--c:${people[0]}" x="16" y="42" width="56" height="56" rx="16" fill="var(--line)"/><rect x="88" y="54" width="58" height="12" rx="6" fill="var(--ink)"/><rect x="88" y="76" width="38" height="10" rx="5" fill="var(--dim)"/><rect x="162" y="50" width="62" height="40" rx="14" fill="var(--hot)"/><path d="M193 60v20M183 70h20" stroke="var(--on-hot)" stroke-width="4" stroke-linecap="round"/>` },
];
