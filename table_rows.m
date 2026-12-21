function table_rows(out)
% Numerical booktabs rows, kept separate from the typeset document.
totals = readtable('results/totals.csv','TextType','string','VariableNamingRule','preserve');
c = readtable('results/comparison.csv','TextType','string');
z = readtable('results/stages.csv','TextType','string');
opts = detectImportOptions('results/offsets.csv','TextType','string');
opts = setvartype(opts,{'id','model','offsets'},'string');
d = readtable('results/offsets.csv',opts);
dates = ["2024-07-28","2024-10-28","2024-08-08","2025-01-13","2024-06-30"];
models = ["SWE-agent","Agentless 1.5","RepoGraph","OrcaLoca","A0"];
fid = start(out,"archive");
for i=[5 1 3 2 4]
    emit(fid, sprintf('%s & %s & %d & %d',models(i),dates(i),totals.recorded(i),totals.nonempty(i)));
end
fclose(fid);
fid=start(out,"comparison");
x = c(c.stage=="patch" & c.group=="all",:);
assert(height(x)==24);
for i=1:4:height(x)
    v=x(i:i+3,:);
    assert(isequal(v.metric,["file";"function";"line";"resolved"]));
    venue="";
    if i==1, venue="FSE"; end
    if i==13, divider(fid); venue="ICLR"; end
    model=models(totals.model==v.model(1));
    if model=="A0", model="Agentless A0"; end
    line = sprintf('%s & %s',venue,model);
    for j=1:3
        line=[line sprintf(' & %.1f & %.2f & $%d$',v.published(j),v.rerun_pct(j),v.delta_n(j))]; %#ok<AGROW>
    end
    emit(fid,[line sprintf(' & %d/%d',v.reported_count(4),v.rerun_count(4))]);
end
fclose(fid);
fid=start(out,"groups");
x = c(c.group~="all",:);
names=["文件","函数","行"];
for i=1:height(x)
    if i==4, divider(fid); end
    labels=["通过","$n=89$","","其余","$n=211$",""];
    emit(fid,sprintf('%s & %s & %.1f & %.2f & $%+d$',labels(i),names(mod(i-1,3)+1),...
        x.published(i),x.rerun_pct(i),x.delta_n(i)));
end
fclose(fid);
fid=start(out,"matching");
x = c(c.study=="ICML25" & c.metric~="resolved",:);
for i=1:2:height(x)
    emit(fid,sprintf('%s & %d & %d & %d & %d',x.model(i),x.reported_count(i),...
        x.rerun_count(i),x.reported_count(i+1),x.rerun_count(i+1)));
end
fclose(fid);
fid=start(out,"transitions");
for i=1:2
    emit(fid,sprintf('%s & %d & %d & %d & %d',names(i),z.both(i),z.search_only(i),z.patch_only(i),z.neither(i)));
end
fclose(fid);
fid=start(out,"alignment");
keys=unique(d.id,'stable');
for i=1:numel(keys)
    v=d(d.id==keys(i) & d.model~="A0",:);
    assert(height(v)==4);
    offsets=split(string(v.offsets(1)),"|");
    assert(all(isfinite(str2double(offsets))));
    offsets=string(compose('%+d',str2double(offsets)));
    offsets(offsets=="+0")="0";
    key=extractAfter(keys(i),"__");
    key=replace(replace(key,"matplotlib-","Matplotlib-"),"sympy-","SymPy-");
    emit(fid,sprintf('%s & $%s$ & %d',key,join(offsets(:),","),sum(v.line_after>v.line_before)));
end
fclose(fid);
fid=start(out,"changes");
for i=1:height(totals)
    v=d(d.model==totals.model(i),:);
    emit(fid,sprintf('%s & %d & %d & %d & %d',models(i),sum(v.after>v.before),...
        sum(v.after<v.before),sum(v.line_after>v.line_before),sum(v.line_after<v.line_before)));
end
fclose(fid);
end

function fid=start(out,name)
fid=fopen(fullfile(out,name+".tex"),'w','n','UTF-8');
assert(fid~=-1);
end

function emit(fid,line)
fprintf(fid,'%s %s\n',line,char([92 92]));
end

function divider(fid)
fprintf(fid,'%smidrule\n',char(92));
end
