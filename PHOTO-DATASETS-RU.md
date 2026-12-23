# Furniture photographs for Sylva Twin

## DIP-22 catalog references

The [photo manifest](frontend/catalog-photos.json) contains ten Wikimedia Commons file records reviewed on 23 December 2026. Each of the ten product types has one reference. Each record includes the original filename, credit, source link, date and license or public domain declaration. Category assignments follow the file titles, author descriptions and captions. The selection distinguishes a [complete kitchen](https://commons.wikimedia.org/wiki/File:Modern_Kitchen.jpg) from an [individual kitchen cabinet](https://commons.wikimedia.org/wiki/File:KraftMaid_Wall_Cabinet_Lazy_Susan.jpg).

In **New order**, choose an item and expand **Reference photo** under its parameters. The app reads the manifest locally. Following a link opens the original source or license in another tab. The archive contains metadata and links only. No remote image loads automatically. There is no image transformation, classification or contribution to lead-time model training.

Examples include period objects, and their construction details may differ from the product ordered. The photos illustrate a category. They provide no information about order counts, factory capacity or actual completion times.

Before republishing an image, check the file page for current notices, preserve the requested credit, identify changes and link the selected license and source. Adapted material subject to ShareAlike has additional distribution requirements. See the [Wikimedia reuse guide](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) and [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Each record links its specific version. Other rights can still apply.

Run `node --test frontend/tests/catalog-photos.test.mjs` to check the local manifest and link behavior. The offline tests verify ten unique category mappings, permitted destinations and isolated order entry. They do not verify ongoing availability of third-party pages.

## Alternative for larger samples — Amazon Berkeley Objects

Reviewed 17 December 2026. ABO was considered for a larger visual dataset. The ten linked examples above come from Wikimedia Commons.

ABO contains photographs of real Amazon products and metadata including names, categories, materials, dimensions and other attributes. It mixes furniture with other products. **Its 147,702 product listings and 398,212 unique catalog images describe the entire ABO collection, not furniture alone.** Catalog photographs, turntable images, 3D models and synthetic renderings are separate published components. To meet a furniture-photo requirement, select catalog photographs of furniture products. See the [official ABO page](https://amazon-berkeley-objects.s3.amazonaws.com/index.html).

The official page includes a real furniture example: a Stone & Beam sofa, `item_id=B075X4QMX3`, `product_type=SOFA`, `main_image_id=814aS-KaUBL`. This is a confirmed example, not an audit of all categories. **Coverage of complete kitchen sets, wardrobes and all options in our catalog has not been established.** The page provides title/product-type search. An individual cabinet must not automatically be labeled a complete kitchen.

## License for the data and images

The current ABO dataset license is **CC BY 4.0**, not merely a software-code license. The AWS Registry explains that the license for all materials changed from CC BY-NC to CC BY in 2023. Older papers or third-party copies may still show BY-NC, so the selection relies on current primary documentation. See the [AWS Open Data Registry](https://registry.opendata.aws/amazon-berkeley-objects/).

The license permits copying and distribution of original and modified material subject to its conditions. Selected images in a public repository need attribution, their source, a license link and a record of changes. Do not imply Amazon endorses the project. The license does not grant trademark rights. See the [original ABO license](https://amazon-berkeley-objects.s3.amazonaws.com/LICENSE-CC-BY-4.0.txt).

Official attribution credits the data, images and 3D models to **Amazon.com**. Dataset preparation authors are listed in the official page's Attribution section. Publications should also cite **Collins et al., “ABO: Dataset and Benchmarks for Real-World 3D Object Understanding,” CVPR 2022**. See the [Amazon Science dataset record](https://www.amazon.science/code-and-datasets/amazon-berkeley-objects-abo-dataset).

## Optional future use of ABO

1. Select furniture records by `product_type`, category path and title; manually verify their mapping to project categories.
2. Create a manifest with `item_id`, `main_image_id`, original type, project category, source URL, attribution, license and transformations. Do not label an unverified kitchen cabinet as a whole kitchen.
3. For an image classifier, split **by product** so photographs of the same item cannot enter both training and test. Computer vision is optional for catalog illustration; a photo can simply illustrate the selected product type.
4. Publish a small reviewed subset with attribution and a reproducible selection list. The full image archive is large and was not downloaded or published during this review.

Photographs do not provide painting duration, drying time, machine loading or actual order-completion dates. They cannot supply honest training labels for those targets. A photograph also does not automatically produce machine geometry or operating state. Twin states must come from order operations, scheduling and worker-reported events; visual assets represent those states.

## Alternative: Open Images V7

[Open Images V7](https://storage.googleapis.com/openimages/web/index.html) can be considered for furniture photographs in real rooms. It is a general visual dataset, not a factory log. Its annotations use CC BY 4.0 and images are listed as CC BY 2.0; the publisher requires users to verify each image's license. Do not redistribute images in bulk based only on the annotation license. See the [official V7 facts and licenses](https://storage.googleapis.com/openimages/web/factsfigures_v7.html).

Individual checks can use `OriginalLandingURL`, `License`, `Author` and `Title`, documented on the [official download page](https://storage.googleapis.com/openimages/web/download_v7.html). Relevant furniture classes and counts were not audited in this review. **ABO is the primary choice** for its dataset-level licensing clarity; Open Images remains an alternative requiring image-specific checks.

## Completed and pending work

- Identified the photo source and reviewed primary publication terms.
- Confirmed a furniture example on the official page.
- Did not add photographs to completion-date training or present them as production data.
- Added ten linked examples with photo-specific credits and license references. Image classification and machine reconstruction remain outside the current scope.

Details, review date and an example record are retained in `photo-dataset-sources.json`.
