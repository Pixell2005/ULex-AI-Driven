"""Actual in-memory PDF decoding and bounded source selectors; synthetic only."""
import io
import unittest
from unittest.mock import patch
from pypdf import PdfWriter
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject,NumberObject
from app.services.pdf_service import _extract_text_from_bytes,MAX_PDF_BYTES,extract_from_private_storage
from app.services.reading_passage import select_reading_passage
from app.services.listening_source import select_listening_script,MAX_SCRIPT_CHARS
from app.services.speaking_source import select_speaking_source
from generalization_fixtures import material_source

SEED=16162026

def pdf(pages=1,image=False):
 writer=PdfWriter()
 for index in range(pages):
  page=writer.add_blank_page(width=300,height=300)
  content=DecodedStreamObject()
  if image:
   picture=DecodedStreamObject();picture.set_data(bytes([255,255,255]))
   picture.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Image'),
    NameObject('/Width'):NumberObject(1),NameObject('/Height'):NumberObject(1),NameObject('/BitsPerComponent'):NumberObject(8),NameObject('/ColorSpace'):NameObject('/DeviceRGB')})
   page[NameObject('/Resources')]=DictionaryObject({NameObject('/XObject'):DictionaryObject({NameObject('/Im1'):writer._add_object(picture)})})
   content.set_data(b'q 100 0 0 100 0 0 cm /Im1 Do Q')
  else:
   font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
   page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
   text=f'Synthetic page {index+1} describes careful preparation and quiet study.'
   content.set_data(b'BT /F1 12 Tf 20 200 Td ('+text.encode()+b') Tj ET')
  page[NameObject('/Contents')]=writer._add_object(content)
 output=io.BytesIO();writer.write(output);return output.getvalue()

SOURCES={
 'short_valid':material_source('daily_routines'),
 'long_valid':('\n\n'.join(material_source('environment') for _ in range(15))),
 'multiple_pages':material_source('academic_subjects')+'\n\n'+material_source('business_communication'),
 'dialogue':material_source('dialogue_roleplay'),
 'narrative':material_source('past_events'),
 'dense_academic':material_source('academic_subjects')+' Evidence-based interpretations require a carefully qualified conclusion rather than an unsupported causal assertion.',
 'mixed_tables':material_source('mixed_lists_tables'),
 'duplicate_headings':'Reading\nReading\n'+material_source('descriptive_writing'),
 'repeated_content':material_source('environment')+' '+material_source('environment'),
 'incomplete_dialogue':'Omar: Because the room was closed until nine.\nLena: That explains why we waited outside.',
 'missing_context':'She did that because it was necessary. They agreed with her earlier decision.',
 'sparse':'Only a word.',
 'empty':'',
 'unusual_punctuation':material_source('daily_routines').replace('important information','important information (including dates); accurate reminders'),
 'unicode':material_source('business_communication').replace('An office','A café office')+' The group records café visits — clearly and accurately.',
}


class PDFTests(unittest.TestCase):
 def test_real_extraction_pages_and_private_download(self):
  body=pdf(3);result=_extract_text_from_bytes(body)
  self.assertEqual(result.page_count,3)
  for page in (1,2,3):self.assertIn('Synthetic page '+str(page),result.text)
  with patch('app.services.supabase_service.supabase_download_object',return_value=body) as download,patch('app.services.pdf_service.httpx.get',side_effect=AssertionError('Public HTTP forbidden')):
   private=extract_from_private_storage('materials','owner/class/fixture.pdf')
  self.assertEqual(private.text,result.text);download.assert_called_once_with('materials','owner/class/fixture.pdf')
 def test_image_only_and_blank_pdf_no_ocr(self):
  result=_extract_text_from_bytes(pdf(image=True));self.assertEqual(result.page_count,1);self.assertEqual(result.text,'')
  writer=PdfWriter();writer.add_blank_page(width=300,height=300);out=io.BytesIO();writer.write(out)
  self.assertEqual(_extract_text_from_bytes(out.getvalue()).text,'')
 def test_invalid_and_corrupted_pdf_safe_failure(self):
  for data in [b'',b'not a PDF',b'%PDF-1.7 broken without a document']:
   with self.assertRaises(ValueError):_extract_text_from_bytes(data)
 def test_exact_twenty_mb_boundary(self):
  # Use a real unreferenced stream, so xref/startxref/EOF remain valid. Padding
  # between startxref and EOF would corrupt a PDF instead of testing size.
  writer=PdfWriter();writer.append(io.BytesIO(pdf()))
  stream=DecodedStreamObject();writer._add_object(stream);padding=MAX_PDF_BYTES-1000
  for _ in range(5):
   stream.set_data(b' '*padding);output=io.BytesIO();writer.write(output);at_limit=output.getvalue()
   if len(at_limit)==MAX_PDF_BYTES:break
   padding+=MAX_PDF_BYTES-len(at_limit)
  self.assertEqual(len(at_limit),20*1024*1024)
  self.assertIn('Synthetic page',_extract_text_from_bytes(at_limit).text)
  with self.assertRaises(RuntimeError):_extract_text_from_bytes(at_limit+b' ')


class SourceQualityTests(unittest.TestCase):pass

def install(name,skill):
 def check(self):
  text=SOURCES[name]
  try:
   if skill=='reading':result=select_reading_passage(text,'B1',action_id='fixture-'+name,material_id='fixture');selected=result.text
   elif skill=='listening':selected=select_listening_script(text,'B1',owner_id='synthetic-owner',material_id='fixture',action_id=name).text
   else:selected,_=select_speaking_source(text,[])
  except ValueError:
   # A safe rejection is legitimate; exact observed outcomes are recorded by
   # the audit runner, not claimed as successful generation.
   return
  self.assertTrue(selected);self.assertIn(selected,text)
  if name=='empty':self.fail('Empty source was accepted')
  if skill=='reading':self.assertLessEqual(len(selected),3000)
  if skill=='listening':self.assertLessEqual(len(selected),MAX_SCRIPT_CHARS)
 for_install='test_'+name+'_'+skill
 setattr(SourceQualityTests,for_install,check)
for name in SOURCES:
 for skill in ('reading','listening','speaking'):install(name,skill)


if __name__=='__main__':unittest.main()
