import os
import zipfile
import tempfile
import sys
import xml.etree.ElementTree as ET
from urllib.parse import quote
from PIL import Image


def _read_container_opf_root(extract_root: str) -> str:
    """Return the directory that contains the OPF (the EPUB content root).
    If META-INF/container.xml is missing or malformed, fall back to the
    extraction root. The returned path is absolute.
    """
    container_path = os.path.join(extract_root, 'META-INF', 'container.xml')
    try:
        tree = ET.parse(container_path)
        root = tree.getroot()
        # Namespaces per EPUB spec
        ns = {
            'c': 'urn:oasis:names:tc:opendocument:xmlns:container'
        }
        rootfile_el = root.find('.//c:rootfile', ns)
        if rootfile_el is not None:
            full_path = rootfile_el.attrib.get('full-path', '').strip()
            if full_path:
                opf_abspath = os.path.join(extract_root, full_path)
                return os.path.dirname(opf_abspath)
    except Exception:
        pass
    return extract_root


def _to_epub_rel_path(abs_path: str, content_root: str) -> str:
    rel = os.path.relpath(abs_path, start=content_root)
    # EPUB uses forward slashes
    return rel.replace(os.sep, '/')


def check_epub_images(epub_path: str) -> None:
    """
    Extract an EPUB to a temp directory, scan for images under any folder named
    'images', and report:
      1) Images present in the EPUB but not referenced by any .xhtml files
      2) Images whose pixel count >= 5,600,000

    Update per request:
      - Only .xhtml files are considered for reference checks
      - An image is 'used' only if its exact EPUB-relative path appears in XHTML
        (raw or URL-encoded). No filename-only fallback.
      - All subfolders under any 'images' directory are included.

    Output formatting:
      - Bold-style headings (Markdown **...**)
      - Show EPUB-relative paths (relative to the OPF directory)
      - One item per line; blank line between sections
    """
    if not os.path.isfile(epub_path):
        print(f"Error: File not found: {epub_path}")
        return

    if not epub_path.lower().endswith('.epub'):
        print("Error: The file must have a .epub extension.")
        return

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            # Extract the EPUB archive
            with zipfile.ZipFile(epub_path, 'r') as zip_ref:
                zip_ref.extractall(tmpdir)

            # Determine the EPUB content root (folder of OPF)
            content_root = _read_container_opf_root(tmpdir)

            # Collect ONLY .xhtml files and aggregate their contents (lowercased)
            xhtml_files = []
            for dirpath, _, filenames in os.walk(tmpdir):
                for f in filenames:
                    if f.lower().endswith('.xhtml'):
                        xhtml_files.append(os.path.join(dirpath, f))

            xhtml_content = ""
            for file in xhtml_files:
                try:
                    with open(file, 'r', encoding='utf-8') as fh:
                        xhtml_content += fh.read().lower()
                except Exception:
                    # Ignore unreadable files
                    continue

            unreferenced_images = []  # (filename, rel_path)
            oversized_images = []     # (filename, rel_path, w, h, px)

            # Walk all folders and consider only those with a path component == 'images' (case-insensitive)
            for dirpath, _, filenames in os.walk(tmpdir):
                components = [p.lower() for p in dirpath.split(os.sep)]
                if 'images' not in components:
                    continue

                for image_file in filenames:
                    if not image_file.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp')):
                        continue

                    abs_image_path = os.path.join(dirpath, image_file)
                    rel_image_path = _to_epub_rel_path(abs_image_path, content_root)

                    # Size check
                    try:
                        with Image.open(abs_image_path) as img:
                            w, h = img.size
                            px = w * h
                            if px >= 5_600_000:
                                oversized_images.append((image_file, rel_image_path, w, h, px))
                    except Exception:
                        w = h = px = None

                    # Reference check: ONLY exact relative path (raw and URL-encoded) IN .xhtml
                    rel_posix = rel_image_path
                    rel_encoded = quote(rel_posix, safe='/')

                    if (rel_posix.lower() not in xhtml_content
                        and rel_encoded.lower() not in xhtml_content):
                        unreferenced_images.append((image_file, rel_image_path))

            # Write report
            txt_path = f"{os.path.splitext(epub_path)[0]}_image_check.txt"
            with open(txt_path, 'w', encoding='utf-8') as out_f:
                out_f.write("**Unused Images in 'images' Folder**\n")
                if unreferenced_images:
                    for i, (img, rel) in enumerate(unreferenced_images, 1):
                        out_f.write(f"{i}. {img} - {rel}\n")
                else:
                    out_f.write("None\n")

                out_f.write("\n")

                out_f.write("**Images Exceeding Pixel Limit (>= 5,600,000 pixels)**\n")
                if oversized_images:
                    for i, (img, rel, w, h, px) in enumerate(oversized_images, 1):
                        out_f.write(f"{i}. {img}: {w}x{h} = {px} pixels - {rel}\n")
                else:
                    out_f.write("None\n")

            print(f"Results written to: {txt_path}")

    except zipfile.BadZipFile:
        print("Error: The file is not a valid EPUB (ZIP) file.")
    except Exception as e:
        print(f"An error occurred: {e}")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python check_unreferred_images_local_updated.py <path_to_epub_file>')
    else:
        epub_file = sys.argv[1]
        check_epub_images(epub_file)
