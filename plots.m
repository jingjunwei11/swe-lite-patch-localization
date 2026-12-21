function plots
% MATLAB R2024b+. Run from this directory after python3 run.py.
out = fullfile(pwd,'figures');
if ~isfolder(out), mkdir(out); end
T = readtable('results/totals.csv','TextType','string','VariableNamingRule','preserve');
T = T(1:4,:);
assert(isequal(T.model,["SWE-agent";"Agentless";"RepoGraph";"OrcaLoca"]));
ink = [0.12 0.18 0.24]; teal = [0.01 0.40 0.41]; rust = [0.72 0.28 0.12];
gray = [0.44 0.49 0.55]; pale = [0.78 0.83 0.85];
f = figure('Visible','off','Color','w','Units','centimeters','Position',[1 1 16 5.4]);
a = axes(f,'Position',[.155 .18 .81 .68]); hold(a,'on');
set(a,'FontName','Helvetica','FontSize',9,'TickDir','out','TickLength',[0 0],...
    'XLim',[0 260],'YLim',[.52 4.5],'YTick',1:4,'YTickLabel',flipud(T.model),...
    'XTick',0:50:250,'XGrid','on','XColor',ink,'YColor',ink,'Box','off');
p = gobjects(1,3); col = [teal;ink;rust]; shapes = {'o','s','d'};
for i=1:4
    y = 5-i; x = [T.file(i), T{i,4}, T.line(i)];
    plot(a,[x(3) x(1)],[y y],'-','LineWidth',1.25,'Color',pale)
    for j=1:3
        p(j) = plot(a,x(j),y,shapes{j},'MarkerSize',5.4,'MarkerFaceColor',col(j,:),...
            'MarkerEdgeColor',col(j,:),'LineStyle','none');
        text(a,x(j)+5,y+.14,num2str(x(j)),'FontSize',8.5,'Color',col(j,:),...
            'VerticalAlignment','bottom','HorizontalAlignment','left','FontWeight','bold')
    end
end
xlabel(a,'Issues matched (out of 300)','FontSize',9)
legend(a,p,{'File','Function','Line'},'Orientation','horizontal','Location','northoutside',...
    'FontSize',9,'Box','off','AutoUpdate','off');
a.Position=[.155 .20 .81 .64];
exportgraphics(f,fullfile(out,'methods.pdf'),'ContentType','vector','BackgroundColor','white');
close(f)

% Table 7: compare the paper and the patch replay within each original stratum.
C = readtable('results/comparison.csv','TextType','string');
f = figure('Visible','off','Color','w','Units','centimeters','Position',[1 1 16 5.1]);
labels = ["All  (300)","Pass  (89)","Fail  (211)"]; groups = ["all","pass","fail"];
for i=1:3
    a = axes(f,'Position',[.09+.314*(i-1) .18 .266 .59]); hold(a,'on');
    sub = C(C.study=="ICLR25" & C.model=="RepoGraph" & C.group==groups(i) & C.metric~="resolved",:);
    assert(height(sub)==3);
    set(a,'FontSize',8.5,'TickDir','out','TickLength',[0 0],'XGrid','on',...
        'XLim',[0 100],'YLim',[.46 3.56],'YTick',1:3,'XTick',0:25:100,...
        'XColor',ink,'YColor',ink,'YTickLabel',{'Line','Func.','File'},'Box','off');
    if i>1, a.YTickLabel = {}; end
    for j=1:3
        y=4-j; x=[100*sub.reported_count(j)/sub.n(j) sub.rerun_pct(j)];
        plot(a,x,[y y],'-','Color',gray,'LineWidth',1.2);
        k1=plot(a,x(1),y,'o','MarkerSize',5.8,'MarkerEdgeColor',ink,'LineWidth',1,...
            'MarkerFaceColor','white');
        k2=plot(a,x(2),y,'d','MarkerSize',4.8,'MarkerEdgeColor',rust,'MarkerFaceColor',rust);
    end
    title(a,labels(i),'FontSize',9,'Color',ink,'FontWeight','normal');
    if i==2
        L=legend(a,[k1 k2],{'Published (%)','Replay (%)'},'FontSize',8.5,...
            'Orientation','horizontal','Box','off','AutoUpdate','off');
        L.Units='normalized'; L.Position=[.295 .875 .41 .10];
    end
end
exportgraphics(f,fullfile(out,'strata.pdf'),'ContentType','vector','BackgroundColor','white');
close(f)

% Numeric rows for typesetting with booktabs, written directly from the same data.
fid=fopen(fullfile(out,'methods.tex'),'w');
for i=1:4
    fprintf(fid,'%s & %d & %d & %d & %d & %d ',T.model(i),T.nonempty(i),T.file(i),...
        T{i,4},T.line(i),T.resolved(i));
    fprintf(fid,'%s\n',char([92 92]));
end
fclose(fid);
table_rows(out);
disp(version)
end
