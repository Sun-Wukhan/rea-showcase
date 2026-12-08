/* level_loader.c — a tiny game level loader with a realistic bug.
 *
 * Call chain:  main -> load_level -> parse_header
 * Bug: find_section() returns NULL when the file has no TILES section,
 * and parse_header() dereferences that pointer without a NULL check.
 * A well-formed level loads fine; a malformed one segfaults.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

struct LevelHeader {
    uint32_t magic;       /* expected 0x4C564C31 "LVL1" */
    uint32_t version;
    uint32_t tile_count;
    uint32_t enemy_count;
    char     name[16];
};

/* Read an entire file into a heap buffer. Returns NULL on failure. */
static unsigned char *read_file(const char *path, long *out_len)
{
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long len = ftell(f);
    fseek(f, 0, SEEK_SET);
    unsigned char *buf = malloc(len > 0 ? (size_t)len : 1);
    if (!buf) { fclose(f); return NULL; }
    if (len > 0 && fread(buf, 1, (size_t)len, f) != (size_t)len) {
        free(buf);
        fclose(f);
        return NULL;
    }
    fclose(f);
    *out_len = len;
    return buf;
}

/* Find a named section ("TILE", "ENTS", ...) in the file image.
 * Sections are marked by their 4-char tag. Returns a pointer to the
 * bytes right after the tag, or NULL if the section is absent. */
static const unsigned char *find_section(const unsigned char *buf, long len,
                                         const char *tag)
{
    for (long i = 0; i + 4 <= len; i++) {
        if (memcmp(buf + i, tag, 4) == 0)
            return buf + i + 4;
    }
    return NULL;
}

/* Parse the level header that lives at the start of the TILES section. */
static int parse_header(const unsigned char *section)
{
    const struct LevelHeader *hdr = (const struct LevelHeader *)section;

    /* BUG: no check that find_section() actually found the section.
     * If section == NULL, this dereference segfaults. */
    if (hdr->magic != 0x4C564C31) {
        fprintf(stderr, "bad magic: 0x%08x\n", hdr->magic);
        return -1;
    }
    printf("level '%s': version %u, %u tiles, %u enemies\n",
           hdr->name, hdr->version, hdr->tile_count, hdr->enemy_count);
    return 0;
}

static int load_level(const char *path)
{
    long len = 0;
    unsigned char *buf = read_file(path, &len);
    if (!buf) {
        fprintf(stderr, "cannot read %s\n", path);
        return 1;
    }
    const unsigned char *tiles = find_section(buf, len, "TILE");
    int rc = parse_header(tiles);
    free(buf);
    return rc;
}

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: %s <level-file>\n", argv[0]);
        return 2;
    }
    return load_level(argv[1]);
}
