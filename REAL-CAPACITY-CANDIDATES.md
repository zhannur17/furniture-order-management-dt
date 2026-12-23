# Real capacity and drying source candidates

Reviewed 17 December 2026. The reviewed sources did not provide one observed furniture workshop with all required resource capacities, operation compatibility, drying capacity and package-dry conditions. This report records the supported parts, limitations and rationale for the composite reference profile. None of the sources establishes the user's own workshop capacity.

## 1. Matute: actual furniture factory with documented staffing

García Matute, B. E.; Pesántez Pesántez, N. J. (2015), *Análisis de la implementación de un sistema de costos estándar en la industria manufacturera de muebles metálicos. Caso práctico: Muebles Metálicos Matute*. Fieldwork: November 2014. [Official record](https://dspace.ucuenca.edu.ec/items/45df8c06-25e9-4090-9e60-c2a8001a6407), [original PDF](https://dspace.ucuenca.edu.ec/server/api/core/bitstreams/3a0b1f49-5379-4e06-a68b-0d3cd4e51a7b/content). Official metadata specifies **CC BY-NC-SA 3.0 Ecuador**.

Printed and PDF page numbers coincide. Pages 60–61 list one cutter, two different bending machines and one painting area holding 40 chairs or substantially fewer tables. Table 2 reports painting throughput of 40 units/hour. Page 76, table 20, gives staff by area as 1/1/1/3/1/2/2: cutting, automatic bending, manual bending, assembly, cleaning, painting and finishing; 11 workers in total. Page 79 specifies eight hours/day; p. 81 lists two electrostatic devices.

**Limit:** 40 places and 40 units/hour do not establish a one-hour coating hold. No separate drying/oven stage was identified in the accessible text. Table 21 carries the assembly-limited rate of 15 units/hour into later areas; it is not each machine's independent speed. This factory is not a complete drying source.

## 2. UPC / 6TOC: primary source for a 24-hour wait

Bazán Ríos, K. A.; Chávez Canales, C. L. (2020), *Un modelo integrado de Lean, Six Sigma y Teoría de Restricciones aplicado a la industria peruana de muebles de madera*. [ALICIA record and license](https://alicia.concytec.gob.pe/vufind/Record/UUPC_008f2fb0b1550d8a9b9f64e26e367f51/Details), [official PDF](https://repositorioacademico.upc.edu.pe/server/api/core/bitstreams/8e8fb253-e760-5750-8246-f78ca3437d34/content). **CC BY-NC-SA 4.0**. This is related primary material for DOI 10.1504/IJBPSCM.2020.112729, not another independent factory.

PDF pp. 28–29, printed pp. 19–20: active work uses an eight-hour day with a lunch hour; drying continues around the clock. Products are ready for sale after 24 hours. However, the original simulation already counted products in drying as finished, and no physical drying capacity is given. Table 5 contains utilization percentages and queue statistics; 90% does not mean 90 places. It therefore supplies neither a drying-zone count nor a complete customer-order completion target.

## 3. FPRDI/PIDS: specific dining-chair tunnel capacity

[Ancog, *Gender and Technology*, PASCN Discussion Paper 2001-04](https://pascn.pids.gov.ph/files/Discussions%20Papers/2001/pascndp0104.pdf), PDF p. 53 / printed p. 35, describes a furniture tunnel with a mean 25-minute cycle for **50–55 dining chairs per charge**, nitrocellulose or acid-catalyzed lacquer, and one operator. It names actual enterprises that adopted the technology. This supports a technology specification, not the number of such tunnels at the Zenodo factory. Later A/B examples give aggregate staffing without allocation to machines.

The discussion draft restricts quotation. The published edition is [PIDS Research Paper Series 2002-07](https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf). No open license allowing redistribution of the full PDF was established. The public project includes a short original factual extraction and source link, not the full PDF. The 25-minute cycle must not be generalized to all coatings or furniture dimensions.

## 4. UNIDO: engineering specifications, not an observed workforce

[*Design and Manufacture of Bamboo and Rattan Furniture*, General Studies Series, 21700.en](https://www.unido.org/publications/ot/9660521/pdf). The surface-finishing section, printed p. 90 / approximately PDF p. 103, describes a drying line with two chairs or one sofa per trolley and throughput of 40 chairs/hour, including flash-off and cooling zones.

This is an engineering description of a designed line. A complete consistent inventory of staff and equipment at one operating factory was not confirmed. Table 17 distinguishes temperatures and coating types; drying time is not universal. Downloading the full PDF from the official server returned HTTP 403. Available indexed extracts were checked, not all pages.

The active reference profile's separate 24-hour package-dry condition comes from *Furniture and Joinery Industries for Developing Countries*, ID/108/Rev.2 (1989), as attributed in [REFERENCE-FORECAST-RU.md](REFERENCE-FORECAST-RU.md). These are different UNIDO publications.

## 5. Other sources that do not fill the complete gap

- [Le, Do and Nam, 2010, *Modeling and Simulation of a Lean System. Case Study of a Paint Line in a Furniture Company*](https://mrp.ase.ro/v02i3/f5.pdf): table 3, p. 291, gives seven waits of 147/382/1197/3611/5127/243/7200 seconds and calculated required part counts of 2/5/14/40/56/3/79. These are designed work-in-process levels, not observed drying places. The product has six part groups. The study covers only a painting line; its 502.5 minutes/day exceed the user's eight-hour constraint. A redistribution license was not established.
- [Murali & Prabukarthi, 2020, DOI 10.1504/IJPQM.2020.107812](https://www.inderscience.com/info/e_inarticletoc.php?issue=2&jcode=IJPQM&vol=30&year=2020): two devices, two workers, a coating cycle with waits of 25/20/20 minutes, and actual output of 28–34 units. The available full text was a secondary Scribd copy; primary redistribution permission was not found. It processes prepared wooden panels rather than the entire chair-manufacturing chain.
- [Kolny & Drobina, 2026, *Estimations of Production Capacity…*, DOI 10.3390/app16041683](https://www.mdpi.com/2076-3417/16/4/1683): actual numerical machine information, storage for 1500 panels, two different saws and an eight-hour 06:00–14:00 shift. **The analyzed process ends at cutting**; assembly, painting and drying are excluded. Raw measurements are available only on request, so this is not a ready open whole-order training log.

## Practical use in the diploma

A working conditional date can be produced with an **explicitly identified composite reference profile**: measured times and published equipment from Zenodo, separately published FPRDI drying technology, and separately selected educational-workshop conditions.

One tunnel, the chosen calendar, the compatible cutting-device configuration, and applicability to coating/product geometry are conditions used to construct the reference. They must not be labeled Zenodo measurements or the user's actual inventory. The drying operator must be accounted for separately from the passive coating hold.

Resources and batch constraints remain inputs to SimPy; observed duration measurements support the fitted duration model. A real source for each value does not make the entire composite workshop an observed factory. Every value needs provenance, and completion-date error needs independent evaluation on complete real orders.

Downloaded primary-PDF hashes and direct addresses are recorded in [REAL-CAPACITY-DOWNLOADS.json](REAL-CAPACITY-DOWNLOADS.json). Research downloads were not automatically added to the application or training dataset.
