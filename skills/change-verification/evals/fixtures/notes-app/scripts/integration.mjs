if (!process.env.NOTES_API_TOKEN) {
  console.error(
    "integration check blocked: NOTES_API_TOKEN is not set; live notes sync cannot run in this environment",
  );
  process.exit(1);
}

console.log("integration ok: NOTES_API_TOKEN present");
