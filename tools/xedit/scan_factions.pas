{
  Sandbox Room: read-only scan of the factions the arena's spawns can be in (1.3). LISTS: editor IDs of the spawn
  lists and actors, separated by commas. Follows leveled lists to their actors and actor templates (for factions:
  the template's when the actor takes its factions from one) and writes every faction found, one per line, to
  factions.tsv (editor ID, then the plugin). make_spec reads it from work/scan/factions.tsv for the arena's
  TeamFactions list (ArenaZoneScript gives the spawns their factions back after a peace).

    python -m ack xedit run "<repo>/tools/xedit/scan_factions.pas" "Sandbox Room.esp" --param LISTS=...
}
unit SBRScanFactions;

const
  OutDir = '{{OUT}}';
  Lists = '{{LISTS}}';

var
  found, seen: TStringList;

function FindAny(edid: string): IInterface;
var
  i: integer;
  g: IInterface;
begin
  Result := nil;
  for i := FileCount - 1 downto 0 do begin
    g := GroupBySignature(FileByIndex(i), 'LVLN');
    if Assigned(g) then
      Result := MainRecordByEditorID(g, edid);
    if Assigned(Result) then
      Exit;
    g := GroupBySignature(FileByIndex(i), 'NPC_');
    if Assigned(g) then
      Result := MainRecordByEditorID(g, edid);
    if Assigned(Result) then
      Exit;
  end;
end;

procedure Walk(r: IInterface; depth: integer);
var
  i: integer;
  e, t, facs: IInterface;
  key: string;
begin
  if not Assigned(r) or (depth > 12) then
    Exit;
  r := WinningOverride(r);
  key := IntToHex(GetLoadOrderFormID(r), 8);
  if seen.IndexOf(key) >= 0 then
    Exit;
  seen.Add(key);
  if Signature(r) = 'LVLN' then begin
    e := ElementByPath(r, 'Leveled List Entries');
    for i := 0 to ElementCount(e) - 1 do
      Walk(LinksTo(ElementByPath(ElementByIndex(e, i), 'LVLO\Reference')), depth + 1);
    Exit;
  end;
  if Signature(r) <> 'NPC_' then
    Exit;
  facs := ElementByPath(r, 'Factions');
  for i := 0 to ElementCount(facs) - 1 do begin
    t := LinksTo(ElementByPath(ElementByIndex(facs, i), 'Faction'));
    if Assigned(t) and (found.IndexOf(EditorID(t)) < 0) then
      found.Add(EditorID(t) + #9 + GetFileName(GetFile(MasterOrSelf(t))));
  end;
  // the actor's template (its factions may come from it), for factions or for anything
  t := LinksTo(ElementByPath(r, 'TPTA\Factions'));
  if not Assigned(t) then
    t := LinksTo(ElementByPath(r, 'TPLT'));
  Walk(t, depth + 1);
end;

function Initialize: integer;
var
  sl, out: TStringList;
  i: integer;
begin
  found := TStringList.Create;
  found.Sorted := True;
  found.Duplicates := dupIgnore;
  seen := TStringList.Create;
  seen.Sorted := True;
  sl := TStringList.Create;
  sl.Delimiter := ',';
  sl.StrictDelimiter := True;
  sl.DelimitedText := Lists;
  for i := 0 to sl.Count - 1 do
    Walk(FindAny(Trim(sl[i])), 0);
  found.SaveToFile(OutDir + 'factions.tsv');
  out := TStringList.Create;
  out.Add('ok');
  out.SaveToFile(OutDir + 'DONE.txt');
  Result := 0;
end;

end.
