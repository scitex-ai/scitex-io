<table width="100%">
<tr>
<td width="75%"><h1>SciTeX IO</h1></td>
<td align="right"><a href="https://scitex.ai"><strong>SciTeX</strong><br>scitex.ai</a></td>
</tr>
</table>

Save tables, arrays, and pictures from a Python script with the same function. SciTeX is a collection of tools for research workflows.

## Quick Start

1. Activate a Python 3.11+ environment in a new, empty folder.
2. Install with <code>pip install scitex-io pillow</code>.
3. Save the example as <code>io-demo.py</code> and run <code>python io-demo.py</code>.

```python
import numpy as np
import pandas as pd
from PIL import Image
from scitex_io import save

outputs = {
    "measurements.csv": pd.DataFrame({"sample": ["A", "B"], "value": [12, 18]}),
    "values.npy": np.array([12, 18]),
    "preview.png": Image.new("RGB", (64, 32), "steelblue"),
}

for name, data in outputs.items():
    print(save(data, name))
```

It writes a CSV table, a NumPy array, and a PNG image, and prints each saved path.

With relative filenames, SciTeX IO puts these script outputs in <code>io-demo_out/</code>. Keeping them together makes it easier to find the files this script produced. Each call returns the path it wrote.

Tested with 0.16.0.

Other formats include JSON, YAML, Excel (.xlsx, with openpyxl), and Parquet (with PyArrow or fastparquet).

<table width="100%">
<tr>
<td align="center" width="33%"><a href="docs/gallery/io-csv.png"><img src="docs/gallery/io-csv.png" alt="The two example samples and their values"></a><br>CSV table</td>
<td align="center" width="33%"><a href="docs/gallery/io-array.png"><img src="docs/gallery/io-array.png" alt="The two saved NumPy values"></a><br>NumPy array</td>
<td align="center" width="33%"><a href="docs/gallery/io-png.png"><img src="docs/gallery/io-png.png" alt="The blue PNG saved by the example"></a><br>PNG image</td>
</tr>
</table>
