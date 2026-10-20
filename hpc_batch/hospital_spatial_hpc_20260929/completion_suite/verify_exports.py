"""Run with a Python installation containing pypdf; no font installation needed."""
from pathlib import Path
import argparse,json,hashlib,subprocess,xml.etree.ElementTree as ET
from pypdf import PdfReader
ap=argparse.ArgumentParser();ap.add_argument('directory',type=Path);ap.add_argument('--pdffonts',required=True);a=ap.parse_args()
rows=[]
for p in sorted(a.directory.glob('F*.svg')):
    tree=ET.parse(p);images=[e for e in tree.iter() if e.tag.rsplit('}',1)[-1]=='image'];assert not images,p
    pdf=p.with_suffix('.pdf');r=PdfReader(pdf);assert len(r.pages)==1 and len(r.pages[0].images)==0,pdf
    font_report=subprocess.check_output([a.pdffonts,str(pdf)],text=True)
    assert 'MicrosoftYaHei' in font_report and 'yes' in font_report,pdf
    rows.append(dict(figure=p.stem,svg_raster_images=len(images),pdf_raster_images=len(r.pages[0].images),pdf_pages=len(r.pages),fonts=font_report,
                     svg_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest()))
assert len(rows)==6
(a.directory/'vector_and_font_check.json').write_text(json.dumps(dict(figures=rows,all_vector=True,font='Microsoft YaHei',note='Technical checks; visible layout inspected separately.'),ensure_ascii=False,indent=2))
print('Verified all six SVG/PDF groups: no raster images, fonts embedded.')
