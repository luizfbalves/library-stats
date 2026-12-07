"""Tracker pages made up by hand, shaped like tracker.php results. No real page is stored."""


def row(topic, seeds, leeches, *, seed_cell=None, leech_cell=None):
    seed_cell = seed_cell or f'<td class="row4 nowrap" data-ts_text="{seeds}"><b class="seedmed">{seeds}</b></td>'
    leech_cell = leech_cell or f'<td class="row4 leechmed bold" title="Leechers">{leeches}</td>'
    return f"""
<tr id="trs-tr-{topic}" class="tCenter hl-tr">
  <td class="row1 t-ico"><span class="tor-icon tor-approved">&radic;</span></td>
  <td class="row1 f-name-col"><a class="gen f" href="tracker.php?f=1605">Nintendo Switch</a></td>
  <td class="row4 med tLeft t-title-col tt">
    <a data-topic_id="{topic}" class="med tLink tt-text ts-text hl-tags bold" href="viewtopic.php?t={topic}">Game {topic} [NSP]</a>
  </td>
  <td class="row1 u-name-col"><a class="med ts-text" href="tracker.php?pid=1">someone</a></td>
  <td class="row4 small nowrap tor-size" data-ts_text="1048576"><a class="small tr-dl dl-stub" href="dl.php?t={topic}">1 MB</a></td>
  {seed_cell}
  {leech_cell}
  <td class="row4 small number-format">123</td>
  <td class="row4 small nowrap" data-ts_text="1700000000"><p>14-Nov-23</p></td>
</tr>"""


def page(*rows):
    return f"""<!DOCTYPE html><html><head><title>Tracker :: RuTracker.org</title></head><body>
<div id="page_container"><a href="profile.php?mode=viewprofile">me</a>
<table class="forumline tablesorter" id="tor-tbl"><thead><tr><th>Seeds</th><th>Leech</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></body></html>"""


EMPTY = page('<tr><td class="row1 tCenter pad_8" colspan="10">Nothing found</td></tr>')
LOGIN = """<html><body><form action="login.php" method="post">
<input type="text" name="login_username"><input type="password" name="login_password"></form></body></html>"""
CLOUDFLARE = """<!DOCTYPE html><html><head><title>Just a moment...</title></head>
<body><div id="challenge-platform"></div></body></html>"""
CHANGED = """<html><body><table class="forumline" id="results"><tr><td>1</td></tr></table></body></html>"""
