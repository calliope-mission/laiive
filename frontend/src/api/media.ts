import { supabase } from "@/auth/supabase";

/** What the bucket accepts — the same list migration 30 pins on it. */
export const IMAGE_ACCEPT = "image/jpeg,image/png,image/webp";
/** The bucket's own cap; checked here first so the refusal is a sentence, not a 413. */
export const IMAGE_MAX_BYTES = 2 * 1024 * 1024;

/**
 * Browser → bucket `media`, straight: nothing passes through the gateway.
 * Storage's row policy asks user_may_edit about the path, so only somebody
 * who may edit the record may give it a photo. The public URL then goes up in
 * the ordinary PATCH as `fields.image_url`, which the gateway accepts only
 * under this entity's folder.
 *
 * ponytail: the old object is never deleted on replace — 1 GB over 2 MiB is
 * five hundred replacements before it matters. Cleanup = remove([oldPath])
 * under the same policy.
 */
export async function uploadEntityImage(
  type: "venue" | "artist",
  uid: string,
  file: File,
): Promise<string> {
  const ext = file.type.startsWith("image/") ? file.type.slice("image/".length) : "bin";
  const path = `${type}/${uid}/${crypto.randomUUID()}.${ext}`;
  const { error } = await supabase.storage
    .from("media")
    .upload(path, file, { contentType: file.type, upsert: false });
  if (error) throw new Error(error.message);
  return supabase.storage.from("media").getPublicUrl(path).data.publicUrl;
}
