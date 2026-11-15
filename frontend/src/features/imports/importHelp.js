/** The texts behind the "?" tips of the import pages. */
export const IMPORT_HELP = {
  kinds:
    'A PDF is read for its questions and images, a JSON file in the CertPrepper format is taken as it is, and a ZIP ' +
    'holds a JSON file plus an images folder. Nothing is added to an exam until you have reviewed it.',
  onlyNew:
    'Questions the exam already has are skipped, so a second upload of the same dump does not create duplicates. ' +
    'This is off when you replace the exam.',
  replace:
    "The exam's current questions are deleted first, then the uploaded ones are added. Use it to swap a bad dump " +
    'for a corrected one, but anything not in the new file is gone.',
  autoApprove:
    'Valid, complete questions are added without you reviewing them one by one; only the others stay for review. ' +
    'Only admins can do this, because nobody checks what goes in.',
  review:
    'A question lands here for review when it is invalid or flagged incomplete, for example choices that are missing. ' +
    'Add puts it into the exam as unverified, Discard leaves it out, and Restore (or Undo) brings your last decision ' +
    'back to undecided. The closest existing questions are listed so you can spot duplicates before adding.',
};
