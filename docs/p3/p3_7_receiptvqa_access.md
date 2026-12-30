# ReceiptVQA: access, permitted portions and author request

Status on 2026-12-29: annotations held (`private/p3/raw/ReceiptVQA/`), **images not downloaded, nothing eligible**, request
**not sent**.

## Official access
- Repository: <https://github.com/phong-lt/LiGT_VQA> (README links the Google Drive folder).
- README: "publicly available exclusively for research purposes"; "licensed under CC BY-NC-SA 4.0".
- Size: 9,500 images, 64,812 questions (7,600 / 950 / 950 images). Images are in `raw_images.zip`, about 15.6 GB.

## Blocker
The authors' set includes receipts taken from MC-OCR, whose licence this project has marked blocked. File names and the
annotation CSVs carry **no origin marker**, so the MC-OCR images cannot be separated. No portion can be declared eligible
today. **Recommendation: get the authors' answer before downloading the archive.**

## Manual download, once the blocker is cleared
1. Open the Google Drive folder linked from the repository README in a browser signed in as yourself.
2. Download `raw_images.zip`. Do not request extra access or bypass any quota message; retry later instead.
3. Save it, unextracted, to `private/p3/raw/ReceiptVQA/drive-2026-12-29/raw_images.zip`.
4. Tell the dataset team. Ingestion will extract into an empty directory, drop the images the authors identify, then run the
   overlap, privacy and annotation checks. Receipts often show cashier names, so expect privacy exclusions.

## Copy-ready author request
Send to the corresponding authors listed in the repository README.

> Subject: ReceiptVQA – which images come from MC-OCR, and terms for research benchmarking
>
> Dear ReceiptVQA authors,
>
> We are preparing a non-commercial research benchmark for Vietnamese and English document understanding and would like to
> include part of ReceiptVQA, which your repository releases under CC BY-NC-SA 4.0.
>
> 1. Which image ids were taken from MC-OCR (or any other earlier dataset)? A list of ids would be enough.
> 2. For those images, do you have permission to redistribute them under CC BY-NC-SA 4.0, and can that be stated in writing?
> 3. For the images you collected yourselves, does the licence cover the images as well as the questions and answers?
> 4. Were personal details (names of cashiers or customers, phone numbers) removed or consented to?
>
> We would use the data for evaluation only, cite your paper, and publish image ids and hashes rather than copies of images
> unless you allow otherwise.
>
> Thank you.
