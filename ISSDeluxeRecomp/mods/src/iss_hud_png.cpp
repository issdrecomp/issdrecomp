/* ISS Deluxe - decodificacao de PNG para o HUD personalizado (iss_hud.c).
 * Ponte em C para o decodificador de imagens do runtime (C++). */
#include <cstdlib>
#include <cstring>
#include <string>

#include "texture_image_decode.h"

extern "C" unsigned char *iss_hud_decode_png(const unsigned char *data, size_t size, int *w, int *h) {
    DecodedTextureImage img;
    std::string err;
    if (!data || !size || !texture_image_decode(data, size, 32u * 1024u * 1024u, img, err)) return nullptr;
    if (!img.width || !img.height || img.rgba.size() < (size_t)img.width * img.height * 4u) return nullptr;
    unsigned char *out = static_cast<unsigned char *>(std::malloc(img.rgba.size()));
    if (!out) return nullptr;
    std::memcpy(out, img.rgba.data(), img.rgba.size());
    *w = (int)img.width;
    *h = (int)img.height;
    return out;
}
