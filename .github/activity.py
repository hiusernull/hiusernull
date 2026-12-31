"""Render one year of aggregate GitHub activity. No external packages."""
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import calendar
import json
import subprocess
import re

QUERY = """
query($from: DateTime!, $to: DateTime!) {
  user(login:"hiusernull") {
    contributionsCollection(from:$from,to:$to) {
      totalCommitContributions totalIssueContributions
      totalPullRequestContributions totalPullRequestReviewContributions
      restrictedContributionsCount
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    repositories(first:100,privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false) {
      totalCount nodes { stargazerCount languages(first:100,orderBy:{field:SIZE,direction:DESC}) {
        edges { size node { name } }
      } }
    }
  }
}
"""
today = datetime.now(ZoneInfo("Europe/Istanbul")).date()
start = today - timedelta(days=364)
data = json.loads(subprocess.check_output([
    'gh','api','graphql','-f','query='+QUERY,'-f',f'from={start}T00:00:00Z',
    '-f',f'to={today}T23:59:59Z'
]))['data']['user']
c = data['contributionsCollection']
days = [(date.fromisoformat(d['date']), d['contributionCount'])
        for week in c['contributionCalendar']['weeks'] for d in week['contributionDays']]
if [day for day,_ in days] != [start+timedelta(days=i) for i in range(365)]:
    raise ValueError("Incomplete contribution calendar")
counts = [n for _,n in days]
total = sum(counts)
runs = ''.join('1' if n else '0' for n in counts).split('0')
streak = len(runs[-1] if counts[-1] else runs[-2])
best = max(map(len,runs))
metrics = [
    ('commits',f"{c['totalCommitContributions']:,}"),
    ('pull requests',f"{c['totalPullRequestContributions']:,}"),
    ('issues',f"{c['totalIssueContributions']:,}"),
    ('streak',f'{streak}d'),('best streak',f'{best}d')
]
white = '#fff6e9'
alt = f'{total:,} contributions · ' + ' · '.join(f'{v} {k}' for k,v in metrics)
svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 250" width="900" height="250" font-family="Inter, Arial, sans-serif">',
       f'<title>{alt}</title>', '<rect width="900" height="250" fill="#0d1117"/>']
def text(x,y,value,size,color='#b8c0c9',weight=400,anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

text(18,32,f'{total:,} contributions in the last year',21,'#f0f6fc',600)
text(882,32,f'{sum(n>0 for n in counts)} active days',16,'#aba8aa',400,'end')
for i,label in enumerate(['Mon','Wed','Fri']):
    text(17,101+31*i,label,13)
offset = (start.weekday()+1)%7
colors = ['#222830','#61252c','#a93133','#ed473c','#ff9276']
last_label = -5
for i,(day,n) in enumerate(days):
    col,row = divmod(i+offset,7)
    x = 60+col*15.5
    if (day.day==1 or (i==0 and day.day<=10)) and col-last_label>=3 and col<=51:
        text(x,63,calendar.month_abbr[day.month],14)
        last_label=col
    color=colors[sum(n>=threshold for threshold in (1,5,20,100))]
    svg.append(f'<rect x="{x}" y="{74+row*15.5}" width="13" height="13" rx="2" fill="{color}"><title>{day} · {n}</title></rect>')
svg.append('<path d="M18 199H882" stroke="#30363d"/>')
for x,(label,num) in zip([18,221,454,581,726],metrics):
    color='#ff5847' if label=='streak' else white
    svg.append(f'<text x="{x}" y="231" font-size="21" fill="{color}" font-weight="700">{num}<tspan dx="8" font-weight="400" font-size="17" fill="#bec5ce">{label}</tspan></text>')
svg.append('</svg>')
repos = data['repositories']['nodes']
languages = {}
for repo in repos:
    for edge in repo['languages']['edges']:
        name = edge['node']['name']
        languages[name] = languages.get(name,0)+edge['size']
size=sum(languages.values())
top=' · '.join(f'{lang} {n/size:.1%}' for lang,n in sorted(languages.items(),key=lambda item:-item[1])[:4] if size)
block=f'''<!-- activity:start -->
<p><img src="assets/activity.svg" width="100%" alt="{alt}"></p>

<details>
<summary><b>{total:,} contributions · More stats</b></summary>

| Last 365 days | Count |
| --- | ---: |
''' + ''.join(f'| {k.capitalize()} | {v} |\n' for k,v in metrics) + f'''| Code reviews | {c['totalPullRequestReviewContributions']} |
| Active days | {sum(n>0 for n in counts)} |

The last 30 days account for **{sum(counts[-30:]):,} contributions**. The annual total includes {c['restrictedContributionsCount']:,} restricted contributions without a public breakdown.

**{len(repos)} public repositories** · {sum(r['stargazerCount'] for r in repos)} stars, excluding forks<br>
{top} by code size

<sub>{start:%d %b %Y} – {today:%d %b %Y}</sub>

</details>
<!-- activity:end -->'''
readme=Path('README.md')
content,replaced=re.subn('<!-- activity:start -->.*?<!-- activity:end -->',lambda _:block,readme.read_text(),flags=re.S)
if replaced!=1:
    raise ValueError("Expected one README activity block")
Path('assets/activity.svg').write_text('\n'.join(svg)+'\n')
readme.write_text(content)
print(alt)
