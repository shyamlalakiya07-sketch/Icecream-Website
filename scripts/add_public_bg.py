from pathlib import Path
import re
root = Path(__file__).resolve().parent.parent / 'templates'
count = 0
for path in sorted(root.glob('*.html')):
    text = path.read_text(encoding='utf-8')
    if 'public_bg.css' in text:
        continue
    if '</head>' in text:
        insert = '    <link rel="stylesheet" href="{{ url_for(\'static\', filename=\'public_bg.css\') }}">\n'
        new_text = re.sub(r'(</head>)', insert + r'\1', text, count=1, flags=re.IGNORECASE)
        if new_text != text:
            path.write_text(new_text, encoding='utf-8')
            count += 1
    else:
        print('NO HEAD FOUND', path)
print(f'Inserted public_bg.css link into {count} files')
