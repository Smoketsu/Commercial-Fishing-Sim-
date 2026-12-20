from pathlib import Path
from uuid import uuid5,NAMESPACE_URL
import re
a=Path('Assets/Minnow')
for p in [a/'Resources/Engineering',*(a/'Resources/Engineering').glob('*'),*a.glob('*/*Engineering*.cs'),*a.glob('Core/*Power*.cs'),a/'Core/AuxBoard.cs']:
 if p.suffix=='.meta':continue
 out=Path(str(p)+'.meta')
 if out.exists():continue
 guid=uuid5(NAMESPACE_URL,'minnow/engineering/'+str(p)).hex
 if p.suffix in ['.wav','.cs']:
  template=a/('Resources/DeckAudio/Bilge.wav.meta' if p.suffix=='.wav' else 'Core/ShipWork.cs.meta')
  txt=re.sub(r'guid: .*','guid: '+guid,template.read_text())
 else:
  kind='folderAsset: yes\nDefaultImporter' if p.is_dir() else 'TextScriptImporter'
  txt=f'fileFormatVersion: 2\nguid: {guid}\n{kind}:\n  externalObjects: {{}}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n'
 out.write_text(txt)
