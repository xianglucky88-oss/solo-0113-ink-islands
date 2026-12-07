/* Minimal SVG -> PNG renderer used to visually inspect generated evidence
 * figures (links the system librsvg/cairo dev libraries). */
#include <librsvg/rsvg.h>
#include <cairo.h>
#include <stdio.h>

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: svg2png input.svg output.png\n");
        return 2;
    }
    GError *err = NULL;
    RsvgHandle *h = rsvg_handle_new_from_file(argv[1], &err);
    if (!h) {
        fprintf(stderr, "svg load failed: %s\n", err ? err->message : "?");
        return 1;
    }
    gdouble w = 0, ht = 0;
    if (!rsvg_handle_get_intrinsic_size_in_pixels(h, &w, &ht) || w <= 0 || ht <= 0) {
        fprintf(stderr, "cannot determine svg intrinsic size\n");
        return 1;
    }
    int iw = (int)(w + 0.5), ih = (int)(ht + 0.5);
    cairo_surface_t *s = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, iw, ih);
    cairo_t *cr = cairo_create(s);
    cairo_set_source_rgb(cr, 1.0, 1.0, 1.0);
    cairo_paint(cr);
    if (!rsvg_handle_render_cairo(h, cr)) {
        fprintf(stderr, "render failed\n");
        return 1;
    }
    cairo_destroy(cr);
    cairo_status_t st = cairo_surface_write_to_png(s, argv[2]);
    cairo_surface_destroy(s);
    g_object_unref(h);
    return st == CAIRO_STATUS_SUCCESS ? 0 : 1;
}
