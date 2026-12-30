import sys,site,io,zipfile

ext=sys.argv[1]
f=io.BytesIO(sys.stdin.buffer.read())
def extract():
    if ext=='.pdf':
        from pypdf import PdfReader
        pdf=PdfReader(f)
        if pdf.is_encrypted:raise ValueError('encrypted')
        for page in pdf.pages:yield page.extract_text()
    elif ext in ('.png','.jpg','.jpeg','.webp'):
        from PIL import Image
        with Image.open(f,formats=['PNG','JPEG','WEBP']) as im:
            yield f'{im.format} {im.width} × {im.height} {im.mode}'
            im.verify()
    else:
        with zipfile.ZipFile(f) as z:
            if sum(i.file_size for i in z.infolist())>64*1024**2:raise ValueError('expanded size')
        f.seek(0)
        if ext=='.docx':
            import docx
            doc=docx.Document(f)
            for p in doc.paragraphs:yield p.text
            for table in doc.tables:
                for row in table.rows:yield '\t'.join(c.text for c in row.cells)
        elif ext=='.xlsx':
            import openpyxl
            for sheet in openpyxl.load_workbook(f,read_only=True,data_only=True,keep_links=False):
                yield sheet.title
                for row in sheet.iter_rows(values_only=True,max_row=500,max_col=64):
                    yield '\t'.join(str(v) if v is not None else '' for v in row).rstrip()
        elif ext=='.pptx':
            import pptx
            for slide in pptx.Presentation(f).slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:yield shape.text
out=''
for line in extract():
    if line:out+=line[:4001]+'\n'
    if len(out)>4000:break
print(out[:4001] or '没有提取到可读文本')
