/** Browsers record webm/mp4, which Gemini may reject. Convert to 16 kHz mono WAV. */
export async function toWav(blob: Blob): Promise<File> {
  const ctx = new AudioContext(), src = await ctx.decodeAudioData(await blob.arrayBuffer()); await ctx.close();
  const off = new OfflineAudioContext(1, Math.ceil(src.duration * 16000), 16000), n = off.createBufferSource(); n.buffer = src; n.connect(off.destination); n.start();
  const pcm = (await off.startRendering()).getChannelData(0), v = new DataView(new ArrayBuffer(44 + pcm.length * 2));
  const s = (o: number, x: string) => [...x].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); s(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); s(36, "data"); v.setUint32(40, pcm.length * 2, true);
  pcm.forEach((x, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true));
  return new File([v.buffer], "voice.wav", { type: "audio/wav" });
}
